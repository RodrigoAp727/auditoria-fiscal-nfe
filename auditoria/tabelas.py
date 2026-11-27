"""Tabelas e regras fiscais de referência usadas pelo gerador e pelo auditor."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from itertools import cycle

# Código IBGE de cada UF: são os dois primeiros dígitos da chave de acesso da NF-e.
UF_CODIGO = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
    "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27",
    "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41",
    "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}

REGIAO = {
    **dict.fromkeys(["AC", "AM", "AP", "PA", "RO", "RR", "TO"], "Norte"),
    **dict.fromkeys(["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"], "Nordeste"),
    **dict.fromkeys(["DF", "GO", "MS", "MT"], "Centro-Oeste"),
    **dict.fromkeys(["ES", "MG", "RJ", "SP"], "Sudeste"),
    **dict.fromkeys(["PR", "RS", "SC"], "Sul"),
}

# Resolução do Senado 22/1989: saídas do Sul e do Sudeste (exceto ES) para o Norte,
# Nordeste, Centro-Oeste e ES usam 7%; as demais operações interestaduais, 12%.
SUL_SUDESTE_SEM_ES = {"SP", "RJ", "MG", "PR", "SC", "RS"}

# Resolução do Senado 13/2012: mercadoria importada (origens 1, 2, 3 e 8) em operação
# interestadual usa 4%, qualquer que seja a UF de destino.
ORIGENS_IMPORTADAS = {"1", "2", "3", "8"}

ORIGEM_DESCRICAO = {
    "0": "Nacional",
    "1": "Importada (importação direta)",
    "2": "Importada (adquirida no mercado interno)",
    "3": "Nacional com mais de 40% de conteúdo importado",
    "8": "Nacional com mais de 70% de conteúdo importado",
}

# Alíquota interna geral. Só o emitente do projeto (SP) precisa dela.
ALIQUOTA_INTERNA = {"SP": Decimal("18")}

CFOPS_DEVOLUCAO = {
    "1201", "1202", "2201", "2202", "5201", "5202", "6201", "6202",
    "1410", "1411", "2410", "2411", "5410", "5411", "6410", "6411",
}


def aliquota_esperada(uf_origem: str, uf_destino: str, origem: str) -> Decimal:
    """Alíquota de ICMS que a operação deveria usar (contribuinte para contribuinte)."""
    if uf_origem == uf_destino:
        try:
            return ALIQUOTA_INTERNA[uf_origem]
        except KeyError as erro:
            raise ValueError(f"Alíquota interna de {uf_origem} não cadastrada") from erro
    if origem in ORIGENS_IMPORTADAS:
        return Decimal("4")
    if uf_origem in SUL_SUDESTE_SEM_ES and uf_destino not in SUL_SUDESTE_SEM_ES:
        return Decimal("7")
    return Decimal("12")


def dv_mod11(numero: str) -> str:
    """Dígito verificador módulo 11 com pesos 2 a 9 da direita para a esquerda.

    É a regra da chave de acesso da NF-e e de cada dígito do CNPJ numérico.
    """
    soma = sum(int(d) * p for d, p in zip(reversed(numero), cycle(range(2, 10))))
    resto = soma % 11
    return "0" if resto < 2 else str(11 - resto)


def cnpj_com_dv(base12: str) -> str:
    """Completa os 12 primeiros dígitos de um CNPJ com os dois dígitos verificadores."""
    primeiro = dv_mod11(base12)
    return base12 + primeiro + dv_mod11(base12 + primeiro)


def chave_valida(chave: str) -> bool:
    return len(chave) == 44 and chave.isdigit() and dv_mod11(chave[:43]) == chave[43]


def dinheiro(valor: Decimal | str | int) -> Decimal:
    """Arredonda para centavos, meio para cima, como no destaque do imposto."""
    return Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def icms(base: Decimal, aliquota: Decimal) -> Decimal:
    return dinheiro(base * aliquota / 100)
