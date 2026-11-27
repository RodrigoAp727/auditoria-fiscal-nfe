"""Linha de comando: python -m auditoria [gerar|auditar|tudo]"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

from .auditar import REGRAS, auditar
from .exportar import exportar
from .gerar import gerar
from .ler import ler_pasta
from .painel import gerar_painel

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "entrada"
MODELO = RAIZ / "dados" / "modelo"
SITE = RAIZ / "site"


def _ler_csv(caminho: Path) -> list[dict[str, str]]:
    with open(caminho, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def comparar_com_gabarito(achados, gabarito: Path) -> tuple[set, set]:
    esperado = {(g["chave"], g["item"], g["regra"]) for g in _ler_csv(gabarito)}
    encontrado = {(a.chave, str(a.n_item or ""), a.regra) for a in achados}
    return esperado - encontrado, encontrado - esperado


def executar_auditoria(entrada: Path, modelo: Path, site: Path | None = None) -> list:
    produtos = {p["codigo"]: p for p in _ler_csv(entrada / "cadastro_produtos.csv")}
    participantes = _ler_csv(entrada / "cadastro_participantes.csv")
    notas = ler_pasta(entrada / "xml")
    achados = auditar(notas, produtos)
    exportar(modelo, notas, achados, produtos, participantes)

    risco = sum((a.valor_em_risco for a in achados if REGRAS[a.regra].quem_pegaria.startswith("SEFAZ não")),
                Decimal("0"))
    print(f"\n{len(notas)} notas lidas · {len({a.chave for a in achados})} com inconsistência "
          f"· {len(achados)} achados · ICMS em risco de autuação: R$ {risco:,.2f}"
          .replace(",", "X").replace(".", ",").replace("X", "."))
    for regra, qtd in Counter(a.regra for a in achados).most_common():
        print(f"  {qtd:4d}  {REGRAS[regra].nome}")

    if (entrada / "gabarito.csv").exists():
        faltou, sobrou = comparar_com_gabarito(achados, entrada / "gabarito.csv")
        print(f"\nConferência com o gabarito: {len(faltou)} erros não encontrados, "
              f"{len(sobrou)} falsos positivos")
    print(f"Modelo para o Power BI gravado em {modelo}")
    if site is not None:
        print(f"Painel web gravado em {gerar_painel(site, notas, achados, produtos)}")
    return achados


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # acentos no terminal do Windows
    parser = argparse.ArgumentParser(description="Auditoria fiscal automatizada de NF-e")
    parser.add_argument("etapa", choices=["gerar", "auditar", "tudo"], nargs="?", default="tudo")
    parser.add_argument("--notas", type=int, default=720, help="quantidade de notas fictícias")
    args = parser.parse_args()

    if args.etapa in {"gerar", "tudo"}:
        resumo = gerar(ENTRADA, n_notas=args.notas)
        print(f"{resumo['notas']} NF-e geradas ({resumo['devolucoes']} devoluções, "
              f"{resumo['notas_com_erro']} com erro plantado) em {ENTRADA / 'xml'}")
    if args.etapa in {"auditar", "tudo"}:
        executar_auditoria(ENTRADA, MODELO, SITE)


if __name__ == "__main__":
    main()
