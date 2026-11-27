"""Regras de auditoria fiscal aplicadas a cada NF-e lida."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from .ler import NotaLida
from .tabelas import CFOPS_DEVOLUCAO, aliquota_esperada, chave_valida, icms

TOLERANCIA = Decimal("0.01")


def _r(valor: Decimal) -> str:
    """Valor em reais no formato brasileiro, para o texto do achado."""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


SEFAZ = "SEFAZ rejeitaria na transmissão"
FISCALIZACAO = "SEFAZ não barra: vira risco de autuação"


@dataclass(frozen=True)
class Regra:
    codigo: str
    nome: str
    gravidade: str
    quem_pegaria: str
    descricao: str
    como_corrigir: str


# A auditoria roda sobre o XML gerado pelo ERP antes da transmissão. Parte dos erros a
# SEFAZ rejeitaria (pegar antes só poupa retrabalho); os de enquadramento tributário ela
# não confere, e são esses que geram imposto recolhido a menor e autuação.
REGRAS = {r.codigo: r for r in [
    Regra("ALIQ_ICMS", "Alíquota de ICMS incorreta", "Alta", FISCALIZACAO,
          "A alíquota destacada não é a esperada para a operação: 18% dentro de SP, 7% ou 12% "
          "entre estados e 4% para mercadoria importada em operação interestadual.",
          "Corrigir a regra fiscal no ERP antes de transmitir. Depois de autorizada, alíquota "
          "não se corrige por CC-e: emitir NF-e complementar ou orientar o estorno do crédito."),
    Regra("CST_CADASTRO", "CST diferente do cadastro fiscal", "Alta", FISCALIZACAO,
          "O item saiu com um CST diferente do previsto no cadastro do produto "
          "(por exemplo, isento quando deveria ser tributado).",
          "Corrigir o cadastro fiscal do produto no ERP; se a nota já saiu, recolher o ICMS "
          "não destacado com NF-e complementar."),
    Regra("NCM_DIVERGENTE", "NCM inválido ou diferente do cadastro", "Média", FISCALIZACAO,
          "NCM com menos de 8 dígitos (o zero à esquerda que some no Excel), genérico "
          "(00000000) ou diferente do cadastro do produto.",
          "Corrigir o NCM no cadastro do produto; se a nota já saiu, emitir CC-e."),
    Regra("CALC_ICMS", "Valor do ICMS não confere", "Alta", SEFAZ,
          "O valor do ICMS do item é diferente de base × alíquota.",
          "Revisar a regra de cálculo e o arredondamento do ERP."),
    Regra("CFOP_UF", "CFOP incompatível com o destino", "Média", SEFAZ,
          "CFOP iniciado em 5 (operação interna) para destinatário de outro estado, ou "
          "iniciado em 6 (interestadual) para destinatário do mesmo estado.",
          "Corrigir o CFOP do pedido ou a regra de CFOP por UF no ERP."),
    Regra("DEVOLUCAO_SEM_REF", "Devolução sem nota referenciada", "Média", SEFAZ,
          "Nota com CFOP de devolução que não informa a chave da NF-e de origem.",
          "Informar a chave da nota de compra no campo de documento referenciado."),
    Regra("TOTAL_DIVERGENTE", "Total da nota não fecha", "Média", SEFAZ,
          "A soma dos itens ou o valor total da nota (produtos − descontos) não bate com o "
          "grupo de totais.",
          "Verificar a integração que monta o XML: os totais devem ser a soma dos itens."),
    Regra("CHAVE_DV", "Chave de acesso inválida", "Média", SEFAZ,
          "O dígito verificador da chave de acesso não confere (módulo 11).",
          "Gerar a chave de novo: o XML foi alterado ou montado com erro."),
]}


@dataclass
class Achado:
    chave: str
    n_item: int | None
    regra: str
    detalhe: str
    valor_em_risco: Decimal = Decimal("0")


def auditar_nota(nota: NotaLida, cadastro: dict[str, dict[str, str]]) -> list[Achado]:
    achados: list[Achado] = []

    def achou(regra: str, detalhe: str, item: int | None = None, risco: Decimal = Decimal("0")) -> None:
        # Só conta como risco o que a SEFAZ deixa passar; o resto ela rejeitaria na transmissão.
        risco = abs(risco) if REGRAS[regra].quem_pegaria == FISCALIZACAO else Decimal("0")
        achados.append(Achado(nota.chave, item, regra, detalhe, risco))

    if not chave_valida(nota.chave):
        achou("CHAVE_DV", f"Chave {nota.chave} com dígito verificador inválido")

    soma_itens = sum((i.valor_produto for i in nota.itens), Decimal("0"))
    esperado_nf = nota.total_produtos - nota.total_desconto
    if abs(soma_itens - nota.total_produtos) > TOLERANCIA:
        achou("TOTAL_DIVERGENTE", f"Itens somam {_r(soma_itens)}, total de produtos {_r(nota.total_produtos)}",
              risco=soma_itens - nota.total_produtos)
    elif abs(esperado_nf - nota.total_nota) > TOLERANCIA:
        achou("TOTAL_DIVERGENTE", f"Total da nota {_r(nota.total_nota)}, esperado {_r(esperado_nf)}",
              risco=nota.total_nota - esperado_nf)

    if any(i.cfop in CFOPS_DEVOLUCAO for i in nota.itens) and not nota.referencias:
        achou("DEVOLUCAO_SEM_REF", "Devolução sem a chave da NF-e de origem")

    interna = nota.emitente_uf == nota.destinatario_uf
    for item in nota.itens:
        ref = cadastro.get(item.codigo, {})
        esperada = aliquota_esperada(nota.emitente_uf, nota.destinatario_uf, item.origem)

        if (item.cfop.startswith("5") and not interna) or (item.cfop.startswith("6") and interna):
            achou("CFOP_UF", f"CFOP {item.cfop} para destinatário em {nota.destinatario_uf}", item.n_item)

        if not re.fullmatch(r"\d{8}", item.ncm) or item.ncm == "00000000" or item.ncm != ref.get("ncm", item.ncm):
            achou("NCM_DIVERGENTE", f"NCM {item.ncm or '(vazio)'}, cadastro {ref.get('ncm', '?')}", item.n_item)

        if ref and item.cst != ref["cst"]:
            devido = icms(item.valor_produto - item.valor_desconto, esperada) if ref["cst"] == "00" else Decimal("0")
            achou("CST_CADASTRO", f"CST {item.cst}, cadastro {ref['cst']}", item.n_item, devido - item.valor_icms)
            continue

        if item.cst == "00":
            if item.aliquota_icms != esperada:
                achou("ALIQ_ICMS", f"Alíquota {item.aliquota_icms:.0f}%, esperada {esperada:.0f}%",
                      item.n_item, icms(item.base_icms, esperada) - item.valor_icms)
            elif abs(icms(item.base_icms, item.aliquota_icms) - item.valor_icms) > TOLERANCIA:
                calculado = icms(item.base_icms, item.aliquota_icms)
                achou("CALC_ICMS", f"ICMS destacado {_r(item.valor_icms)}, calculado {_r(calculado)}",
                      item.n_item, calculado - item.valor_icms)
    return achados


def auditar(notas: list[NotaLida], cadastro: dict[str, dict[str, str]]) -> list[Achado]:
    return [a for nota in notas for a in auditar_nota(nota, cadastro)]
