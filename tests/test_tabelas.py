from decimal import Decimal

import pytest

from auditoria.tabelas import aliquota_esperada, chave_valida, cnpj_com_dv, dv_mod11, icms


def test_cnpj_exemplo_conhecido():
    assert cnpj_com_dv("112223330001") == "11222333000181"


def test_chave_valida_e_digito_alterado():
    base = "3525011234567800019555001000000001127963937"
    chave = base + dv_mod11(base)
    assert chave_valida(chave)
    assert not chave_valida(chave[:43] + str((int(chave[43]) + 1) % 10))
    assert not chave_valida(chave[:40])


@pytest.mark.parametrize(
    ("destino", "origem", "esperada"),
    [
        ("SP", "0", "18"),  # operação interna
        ("SP", "1", "18"),  # importado dentro do estado não usa 4%
        ("RJ", "0", "12"),  # Sudeste para Sudeste
        ("PR", "0", "12"),  # Sudeste para Sul
        ("BA", "0", "7"),   # Sudeste para Nordeste
        ("ES", "0", "7"),   # ES recebe 7% de SP
        ("AM", "1", "4"),   # importado em operação interestadual
        ("RS", "2", "4"),
    ],
)
def test_aliquota_esperada(destino, origem, esperada):
    assert aliquota_esperada("SP", destino, origem) == Decimal(esperada)


def test_aliquota_de_origem_nordeste_e_sempre_12():
    assert aliquota_esperada("BA", "SP", "0") == Decimal("12")


def test_icms_arredonda_meio_para_cima():
    assert icms(Decimal("100.25"), Decimal("18")) == Decimal("18.05")  # 18,045
