from decimal import Decimal

import pytest

from auditoria.__main__ import comparar_com_gabarito, executar_auditoria
from auditoria.auditar import auditar_nota
from auditoria.gerar import gerar
from auditoria.ler import ItemLido, NotaLida
from auditoria.tabelas import dv_mod11


@pytest.fixture(scope="module")
def lote(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("lote")
    resumo = gerar(pasta / "entrada", n_notas=1500, semente=7, taxa_erro=0.25)
    achados = executar_auditoria(pasta / "entrada", pasta / "modelo")
    return pasta, resumo, achados


def test_encontra_todos_os_erros_plantados_sem_falso_positivo(lote):
    pasta, resumo, achados = lote
    faltou, sobrou = comparar_com_gabarito(achados, pasta / "entrada" / "gabarito.csv")
    assert resumo["notas_com_erro"] > 100
    assert faltou == set()
    assert sobrou == set()


def test_todas_as_regras_aparecem_no_lote(lote):
    from auditoria.auditar import REGRAS

    _, _, achados = lote
    assert {a.regra for a in achados} == set(REGRAS)


def test_modelo_csv_no_padrao_brasileiro(lote):
    pasta, _, _ = lote
    cabecalho, linha = (pasta / "modelo" / "fato_item.csv").read_text(encoding="utf-8-sig").splitlines()[:2]
    assert cabecalho.startswith("id_item;chave;")
    assert "," in linha and "." not in linha.split(";")[11]  # valor_produto com vírgula


def _nota(**mudancas) -> NotaLida:
    base = "3525011234567800019555001000000001112345678"
    item = ItemLido(1, "CAF-110", "Cafeteira", "85167100", "6102", Decimal("10"), Decimal("100.00"),
                    Decimal("1000.00"), Decimal("0"), "1", "00", Decimal("1000.00"), Decimal("4"),
                    Decimal("40.00"))
    for campo, valor in mudancas.pop("item", {}).items():
        setattr(item, campo, valor)
    nota = NotaLida("x.xml", base + dv_mod11(base), 1, "1", "2025-01-02", "Venda", "1", "12345678000195",
                    "SP", "11222333000181", "Cliente", "BA", [], Decimal("1000.00"), Decimal("0"),
                    Decimal("1000.00"), Decimal("40.00"), Decimal("1000.00"), [item])
    for campo, valor in mudancas.items():
        setattr(nota, campo, valor)
    return nota


CADASTRO = {"CAF-110": {"ncm": "85167100", "cst": "00"}}


def test_nota_correta_nao_gera_achado():
    assert auditar_nota(_nota(), CADASTRO) == []


def test_importado_interestadual_com_12_por_cento():
    achados = auditar_nota(_nota(item={"aliquota_icms": Decimal("12"), "valor_icms": Decimal("120.00")}), CADASTRO)
    assert [(a.regra, a.valor_em_risco) for a in achados] == [("ALIQ_ICMS", Decimal("80.00"))]


def test_diferenca_de_um_centavo_e_tolerada():
    assert auditar_nota(_nota(item={"valor_icms": Decimal("40.01")}), CADASTRO) == []


def test_ncm_sem_zero_a_esquerda():
    achados = auditar_nota(_nota(item={"ncm": "8516710"}), CADASTRO)
    assert [a.regra for a in achados] == ["NCM_DIVERGENTE"]
