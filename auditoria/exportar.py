"""Grava o modelo em estrela que o Power BI lê (CSV no padrão brasileiro)."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from .auditar import REGRAS, Achado
from .ler import NotaLida
from .tabelas import CFOPS_DEVOLUCAO, ORIGEM_DESCRICAO, REGIAO, aliquota_esperada, icms

ORDEM_GRAVIDADE = {"Alta": 1, "Média": 2, "Baixa": 3}
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]


def _br(valor: object) -> object:
    """Decimal com vírgula, para o Power BI em português ler sem configurar localidade."""
    return str(valor).replace(".", ",") if isinstance(valor, Decimal) else valor


def _gravar(pasta: Path, nome: str, colunas: list[str], linhas: list[list[object]]) -> None:
    with open(pasta / f"{nome}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(colunas)
        w.writerows([_br(v) for v in linha] for linha in linhas)


def exportar(destino: Path, notas: list[NotaLida], achados: list[Achado],
             produtos: dict[str, dict[str, str]], participantes: list[dict[str, str]]) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    por_nota: dict[str, list[Achado]] = defaultdict(list)
    for a in achados:
        por_nota[a.chave].append(a)

    _gravar(destino, "dim_regra",
            ["regra", "nome", "gravidade", "ordem_gravidade", "quem_pegaria", "descricao", "como_corrigir"],
            [[r.codigo, r.nome, r.gravidade, ORDEM_GRAVIDADE[r.gravidade], r.quem_pegaria,
              r.descricao, r.como_corrigir] for r in REGRAS.values()])

    _gravar(destino, "dim_produto",
            ["cod_produto", "produto", "categoria", "ncm", "origem", "origem_descricao", "cst_cadastro"],
            [[c, p["descricao"], p["categoria"], p["ncm"], p["origem"], ORIGEM_DESCRICAO[p["origem"]], p["cst"]]
             for c, p in produtos.items()])

    _gravar(destino, "dim_participante",
            ["cnpj", "nome", "tipo", "uf", "regiao"],
            [[p["cnpj"], p["nome"], p["tipo"], p["uf"], REGIAO[p["uf"]]] for p in participantes])

    datas = sorted({n.emissao[:10] for n in notas})
    inicio, fim = date.fromisoformat(datas[0]).replace(day=1), date.fromisoformat(datas[-1])
    dias = [date.fromordinal(d) for d in range(inicio.toordinal(), date(fim.year, 12, 31).toordinal() + 1)]
    _gravar(destino, "dim_calendario",
            ["data", "ano", "mes", "nome_mes", "mes_abrev", "ano_mes", "trimestre"],
            [[d.isoformat(), d.year, d.month, MESES[d.month - 1].capitalize(), MESES[d.month - 1][:3],
              f"{d.year}-{d.month:02d}", f"T{(d.month - 1) // 3 + 1}"] for d in dias])

    linhas_nota, linhas_item = [], []
    for n in notas:
        devolucao = any(i.cfop in CFOPS_DEVOLUCAO for i in n.itens)
        meus = por_nota.get(n.chave, [])
        linhas_nota.append([
            n.chave, n.numero, n.emissao[:10], n.natureza, "Devolução" if devolucao else "Venda",
            n.destinatario_cnpj, n.destinatario_uf, REGIAO.get(n.destinatario_uf, ""),
            "Interna" if n.destinatario_uf == n.emitente_uf else "Interestadual",
            n.total_produtos, n.total_desconto, n.total_nota, n.total_base_icms, n.total_icms,
            len(n.itens), len(meus), "Com inconsistência" if meus else "Sem inconsistência",
            sum((a.valor_em_risco for a in meus), Decimal("0")),
        ])
        for i in n.itens:
            esperada = aliquota_esperada(n.emitente_uf, n.destinatario_uf, i.origem)
            tributado = produtos.get(i.codigo, {}).get("cst", "00") == "00"
            esperado = icms(i.valor_produto - i.valor_desconto, esperada) if tributado else Decimal("0")
            linhas_item.append([
                f"{n.chave}-{i.n_item}", n.chave, i.n_item, n.emissao[:10], i.codigo, i.ncm, i.cfop, i.cst,
                i.origem, i.quantidade.normalize(), i.valor_unitario, i.valor_produto, i.valor_desconto,
                i.base_icms, i.aliquota_icms, i.valor_icms, esperada if tributado else Decimal("0"),
                esperado, esperado - i.valor_icms,
            ])

    _gravar(destino, "fato_nota",
            ["chave", "numero", "data_emissao", "natureza", "tipo_operacao", "cnpj_destinatario",
             "uf_destino", "regiao_destino", "operacao", "valor_produtos", "valor_desconto", "valor_nota",
             "base_icms", "valor_icms", "qtd_itens", "qtd_inconsistencias", "status_auditoria",
             "valor_em_risco"],
            linhas_nota)
    _gravar(destino, "fato_item",
            ["id_item", "chave", "n_item", "data_emissao", "cod_produto", "ncm", "cfop", "cst", "origem",
             "quantidade", "valor_unitario", "valor_produto", "valor_desconto", "base_icms",
             "aliquota_icms", "valor_icms", "aliquota_esperada", "icms_esperado", "diferenca_icms"],
            linhas_item)

    emissao = {n.chave: n.emissao[:10] for n in notas}
    _gravar(destino, "fato_inconsistencia",
            ["id", "chave", "id_item", "data_emissao", "regra", "detalhe", "valor_em_risco"],
            [[k, a.chave, f"{a.chave}-{a.n_item}" if a.n_item else "", emissao[a.chave], a.regra,
              a.detalhe, a.valor_em_risco] for k, a in enumerate(achados, start=1)])
