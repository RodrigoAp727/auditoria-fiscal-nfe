"""Gera o painel web interativo (um único index.html, sem servidor)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from .auditar import FISCALIZACAO, REGRAS, Achado
from .ler import NotaLida
from .tabelas import CFOPS_DEVOLUCAO, REGIAO

MODELO_HTML = Path(__file__).with_name("painel_modelo.html")


def _num(valor: Decimal) -> float:
    return float(valor)


def gerar_painel(destino: Path, notas: list[NotaLida], achados: list[Achado],
                 produtos: dict[str, dict[str, str]]) -> Path:
    por_chave = {n.chave: n for n in notas}
    dados = {
        "emitente": notas[0].emitente_uf if notas else "",
        "regras": [
            {"codigo": r.codigo, "nome": r.nome, "gravidade": r.gravidade,
             "fiscalizacao": r.quem_pegaria == FISCALIZACAO, "quem": r.quem_pegaria,
             "descricao": r.descricao, "corrigir": r.como_corrigir}
            for r in REGRAS.values()
        ],
        # chave, data, uf, região, interestadual, devolução, valor da nota, ICMS
        "notas": [
            [n.chave, n.emissao[:10], n.destinatario_uf, REGIAO.get(n.destinatario_uf, ""),
             int(n.destinatario_uf != n.emitente_uf), int(any(i.cfop in CFOPS_DEVOLUCAO for i in n.itens)),
             _num(n.total_nota), _num(n.total_icms)]
            for n in notas
        ],
        "achados": [],
    }
    for a in achados:
        nota = por_chave[a.chave]
        item = next((i for i in nota.itens if i.n_item == a.n_item), None)
        dados["achados"].append({
            "chave": a.chave, "numero": nota.numero, "data": nota.emissao[:10],
            "uf": nota.destinatario_uf, "destinatario": nota.destinatario_nome,
            "item": a.n_item or "", "produto": produtos.get(item.codigo, {}).get("descricao", item.descricao) if item else "",
            "regra": a.regra, "detalhe": a.detalhe, "risco": _num(a.valor_em_risco),
        })

    destino.mkdir(parents=True, exist_ok=True)
    html = MODELO_HTML.read_text(encoding="utf-8").replace(
        "/*__DADOS__*/null", json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    )
    saida = destino / "index.html"
    saida.write_text(html, encoding="utf-8")
    return saida
