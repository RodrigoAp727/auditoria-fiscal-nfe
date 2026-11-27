"""Lê XMLs de NF-e (leiaute 4.00) e devolve cada nota com seus itens."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {"n": "http://www.portalfiscal.inf.br/nfe"}


@dataclass
class ItemLido:
    n_item: int
    codigo: str
    descricao: str
    ncm: str
    cfop: str
    quantidade: Decimal
    valor_unitario: Decimal
    valor_produto: Decimal
    valor_desconto: Decimal
    origem: str
    cst: str
    base_icms: Decimal
    aliquota_icms: Decimal
    valor_icms: Decimal


@dataclass
class NotaLida:
    arquivo: str
    chave: str
    numero: int
    serie: str
    emissao: str
    natureza: str
    finalidade: str
    emitente_cnpj: str
    emitente_uf: str
    destinatario_cnpj: str
    destinatario_nome: str
    destinatario_uf: str
    referencias: list[str]
    total_produtos: Decimal
    total_desconto: Decimal
    total_base_icms: Decimal
    total_icms: Decimal
    total_nota: Decimal
    itens: list[ItemLido] = field(default_factory=list)


def _texto(no: ET.Element | None, caminho: str, padrao: str = "") -> str:
    if no is None:
        return padrao
    achado = no.find(caminho, NS)
    return achado.text.strip() if achado is not None and achado.text else padrao


def _valor(no: ET.Element | None, caminho: str) -> Decimal:
    return Decimal(_texto(no, caminho, "0"))


def ler_nota(arquivo: Path) -> NotaLida:
    raiz = ET.parse(arquivo).getroot()
    inf = raiz.find(".//n:infNFe", NS)
    if inf is None:
        raise ValueError(f"{arquivo.name}: não é uma NF-e (sem infNFe)")
    ide, emit, dest = (inf.find(f"n:{t}", NS) for t in ("ide", "emit", "dest"))
    tot = inf.find("n:total/n:ICMSTot", NS)

    nota = NotaLida(
        arquivo=arquivo.name,
        chave=inf.get("Id", "").removeprefix("NFe"),
        numero=int(_texto(ide, "n:nNF", "0")),
        serie=_texto(ide, "n:serie"),
        emissao=_texto(ide, "n:dhEmi"),
        natureza=_texto(ide, "n:natOp"),
        finalidade=_texto(ide, "n:finNFe"),
        emitente_cnpj=_texto(emit, "n:CNPJ"),
        emitente_uf=_texto(emit, "n:enderEmit/n:UF"),
        destinatario_cnpj=_texto(dest, "n:CNPJ"),
        destinatario_nome=_texto(dest, "n:xNome"),
        destinatario_uf=_texto(dest, "n:enderDest/n:UF"),
        referencias=[r.text.strip() for r in inf.findall("n:ide/n:NFref/n:refNFe", NS) if r.text],
        total_produtos=_valor(tot, "n:vProd"),
        total_desconto=_valor(tot, "n:vDesc"),
        total_base_icms=_valor(tot, "n:vBC"),
        total_icms=_valor(tot, "n:vICMS"),
        total_nota=_valor(tot, "n:vNF"),
    )
    for det in inf.findall("n:det", NS):
        prod = det.find("n:prod", NS)
        grupo = det.find("n:imposto/n:ICMS/*", NS)  # ICMS00, ICMS40, ... (só existe um)
        nota.itens.append(ItemLido(
            n_item=int(det.get("nItem", "0")),
            codigo=_texto(prod, "n:cProd"),
            descricao=_texto(prod, "n:xProd"),
            ncm=_texto(prod, "n:NCM"),
            cfop=_texto(prod, "n:CFOP"),
            quantidade=_valor(prod, "n:qCom"),
            valor_unitario=_valor(prod, "n:vUnCom"),
            valor_produto=_valor(prod, "n:vProd"),
            valor_desconto=_valor(prod, "n:vDesc"),
            origem=_texto(grupo, "n:orig"),
            cst=_texto(grupo, "n:CST"),
            base_icms=_valor(grupo, "n:vBC"),
            aliquota_icms=_valor(grupo, "n:pICMS"),
            valor_icms=_valor(grupo, "n:vICMS"),
        ))
    return nota


def ler_pasta(pasta: Path) -> list[NotaLida]:
    return [ler_nota(arq) for arq in sorted(pasta.glob("*.xml"))]
