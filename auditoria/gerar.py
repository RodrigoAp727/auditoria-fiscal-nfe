"""Gera NF-e fictícias (leiaute 4.00) com erros fiscais plantados.

Cada XML representa a nota como sai do ERP, antes da transmissão (sem assinatura nem
protocolo), e traz os grupos do leiaute oficial que a auditoria usa. Empresas, CNPJs e
chaves são inventados.
Uma parte das notas recebe de propósito um erro fiscal conhecido. A lista desses
erros vai para ``gabarito.csv`` e serve para provar que o auditor acha todos eles,
sem falso positivo.
"""

from __future__ import annotations

import csv
import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from .tabelas import (
    UF_CODIGO,
    aliquota_esperada,
    cnpj_com_dv,
    dinheiro,
    dv_mod11,
    icms,
)

NS = "http://www.portalfiscal.inf.br/nfe"
ET.register_namespace("", NS)
FUSO = timezone(timedelta(hours=-3))

EMITENTE = {
    "cnpj": cnpj_com_dv("123456780001"),
    "nome": "Distribuidora Exemplo de Utilidades Ltda",
    "ie": "111222333444",
    "uf": "SP",
    "municipio": "São Paulo",
}

# código, descrição, NCM, origem, preço de tabela, categoria
PRODUTOS = [
    ("CAF-110", "Cafeteira elétrica 30 xícaras 110V", "85167100", "1", "189.90", "Eletroportáteis"),
    ("CAF-220", "Cafeteira elétrica 30 xícaras 220V", "85167100", "1", "189.90", "Eletroportáteis"),
    ("TOR-110", "Torradeira 2 fatias 110V", "85167200", "1", "129.90", "Eletroportáteis"),
    ("TOR-220", "Torradeira 2 fatias 220V", "85167200", "1", "129.90", "Eletroportáteis"),
    ("AIR-110", "Fritadeira elétrica sem óleo 4L 110V", "85166000", "1", "399.90", "Eletroportáteis"),
    ("AIR-220", "Fritadeira elétrica sem óleo 4L 220V", "85166000", "1", "399.90", "Eletroportáteis"),
    ("FOR-220", "Forno elétrico 44L 220V", "85166000", "0", "549.90", "Eletroportáteis"),
    ("MIC-110", "Micro-ondas 20L 110V", "85165000", "0", "649.90", "Eletroportáteis"),
    ("MIC-220", "Micro-ondas 20L 220V", "85165000", "0", "649.90", "Eletroportáteis"),
    ("SEC-BIV", "Secador de cabelo 1900W bivolt", "85163100", "1", "159.90", "Eletroportáteis"),
    ("FER-110", "Ferro de passar a vapor 110V", "85164000", "0", "119.90", "Eletroportáteis"),
    ("FER-220", "Ferro de passar a vapor 220V", "85164000", "0", "119.90", "Eletroportáteis"),
    ("VEN-40", "Ventilador de mesa 40cm", "84145110", "0", "229.90", "Climatização"),
    ("VEN-30", "Ventilador de mesa 30cm", "84145110", "0", "159.90", "Climatização"),
    ("PAN-INX5", "Jogo de panelas inox 5 peças", "73239300", "0", "459.90", "Cozinha"),
    ("PAN-ALU5", "Jogo de panelas de alumínio antiaderente 5 peças", "76151000", "0", "289.90", "Cozinha"),
    ("POT-PLA10", "Kit potes plásticos herméticos 10 peças", "39241000", "0", "69.90", "Cozinha"),
    ("COP-VID6", "Jogo de copos de vidro 6 unidades", "70133700", "0", "39.90", "Cozinha"),
    ("FAC-INX6", "Jogo de facas de mesa inox 6 peças", "82119100", "0", "49.90", "Cozinha"),
    ("TOA-ROS", "Toalha de rosto de algodão", "63026000", "0", "24.90", "Cama, mesa e banho"),
    ("TOA-BAN", "Toalha de banho de algodão", "63026000", "0", "54.90", "Cama, mesa e banho"),
    ("LED-9W", "Lâmpada LED 9W bivolt", "85395200", "1", "12.90", "Iluminação"),
    ("LED-15W", "Lâmpada LED 15W bivolt", "85395200", "1", "18.90", "Iluminação"),
]

PESO_UF_CLIENTE = {
    "SP": 40, "MG": 10, "RJ": 10, "PR": 7, "RS": 6, "SC": 5, "BA": 5, "PE": 4, "GO": 4,
    "CE": 3, "DF": 3, "ES": 3, "PA": 2, "AM": 2, "MT": 2, "MS": 2, "MA": 1, "PB": 1,
    "RN": 1, "AL": 1, "SE": 1, "PI": 1, "TO": 1, "RO": 1,
}
UF_FORNECEDORES = ["SP", "AM", "SC", "MG"]

PREFIXOS = ["Comercial", "Magazine", "Casa", "Empório", "Loja", "Bazar", "Atacado", "Mercantil"]
NOMES = [
    "Aurora", "Horizonte", "Primavera", "Estrela", "Bom Lar", "Central", "Nova Era",
    "Lar Feliz", "Ponto Certo", "União", "Vitória", "Mirante", "Boa Compra", "Sol Nascente",
    "Ipê", "Jequitibá", "Litoral", "Planalto", "Serra Azul", "Rio Claro",
]
SUFIXOS = ["Ltda", "Comércio Ltda", "S.A.", "e Filhos Ltda"]

# Regras que o gerador sabe plantar e o peso de cada uma no sorteio.
PESO_ERRO = {
    "ALIQ_ICMS": 3,
    "CALC_ICMS": 2,
    "CST_CADASTRO": 2,
    "CFOP_UF": 2,
    "NCM_DIVERGENTE": 2,
    "TOTAL_DIVERGENTE": 1,
    "CHAVE_DV": 1,
}


@dataclass
class Participante:
    cnpj: str
    nome: str
    uf: str
    tipo: str  # Cliente | Fornecedor


@dataclass
class Item:
    codigo: str
    descricao: str
    ncm: str
    origem: str
    cfop: str
    quantidade: int
    valor_unitario: Decimal
    valor_produto: Decimal
    valor_desconto: Decimal
    cst: str = "00"
    base_icms: Decimal = Decimal("0")
    aliquota_icms: Decimal = Decimal("0")
    valor_icms: Decimal = Decimal("0")


@dataclass
class Nota:
    numero: int
    emissao: datetime
    codigo_numerico: str
    natureza: str
    destinatario: Participante
    itens: list[Item]
    referencia: str | None = None
    ajuste_total: Decimal = Decimal("0")
    chave: str = ""
    erros: list[tuple[int | None, str]] = field(default_factory=list)


def _cnpj(rng: random.Random) -> str:
    return cnpj_com_dv(f"{rng.randrange(10**7, 10**8)}0001")


def _participantes(rng: random.Random, n_clientes: int) -> tuple[list[Participante], list[Participante]]:
    ufs, pesos = zip(*PESO_UF_CLIENTE.items())
    usados: set[str] = set()
    clientes = []
    while len(clientes) < n_clientes:
        nome = f"{rng.choice(PREFIXOS)} {rng.choice(NOMES)} {rng.choice(SUFIXOS)}"
        if nome in usados:
            continue
        usados.add(nome)
        clientes.append(Participante(_cnpj(rng), nome, rng.choices(ufs, pesos)[0], "Cliente"))
    fornecedores = [
        Participante(_cnpj(rng), f"Indústria {nome} de Eletrodomésticos Ltda", uf, "Fornecedor")
        for nome, uf in zip(["Paulista", "Amazônia", "Catarinense", "Mineira"], UF_FORNECEDORES)
    ]
    return clientes, fornecedores


def montar_chave(uf: str, emissao: date, cnpj: str, serie: int, numero: int, codigo: str) -> str:
    base = f"{UF_CODIGO[uf]}{emissao:%y%m}{cnpj}55{serie:03d}{numero:09d}1{codigo}"
    return base + dv_mod11(base)


def _calcular_icms(nota: Nota) -> None:
    for item in nota.itens:
        if item.cst == "00":
            item.base_icms = item.valor_produto - item.valor_desconto
            item.aliquota_icms = aliquota_esperada(EMITENTE["uf"], nota.destinatario.uf, item.origem)
            item.valor_icms = icms(item.base_icms, item.aliquota_icms)


def _itens(rng: random.Random, uf_destino: str, devolucao: bool) -> list[Item]:
    interna = uf_destino == EMITENTE["uf"]
    cfop = ("5" if interna else "6") + ("202" if devolucao else "102")
    desconto = Decimal("0.03") if not devolucao and rng.random() < 0.3 else Decimal("0")
    itens = []
    for codigo, descricao, ncm, origem, preco, _ in rng.sample(PRODUTOS, rng.randint(1, 3 if devolucao else 6)):
        quantidade = rng.randint(1, 6) if devolucao else rng.choice([2, 4, 6, 10, 12, 20, 24, 36, 48])
        unitario = dinheiro(Decimal(preco) * Decimal(rng.uniform(0.9, 1.05)))
        total = dinheiro(unitario * quantidade)
        itens.append(Item(codigo, descricao, ncm, origem, cfop, quantidade, unitario, total, dinheiro(total * desconto)))
    return itens


def _plantar_erro(rng: random.Random, nota: Nota) -> None:
    """Aplica um erro fiscal conhecido à nota e registra no gabarito."""
    regras, pesos = zip(*PESO_ERRO.items())
    regra = rng.choices(regras, pesos)[0]
    n = rng.randrange(len(nota.itens))
    item = nota.itens[n]
    if regra == "ALIQ_ICMS":
        # Erros clássicos: ignorar os 4% do importado, trocar 7% por 12% e vice-versa.
        trocas = {Decimal("4"): Decimal("12"), Decimal("7"): Decimal("12"),
                  Decimal("12"): Decimal("7"), Decimal("18"): Decimal("12")}
        item.aliquota_icms = trocas[item.aliquota_icms]
        item.valor_icms = icms(item.base_icms, item.aliquota_icms)
    elif regra == "CALC_ICMS":
        item.valor_icms = dinheiro(item.valor_icms * Decimal(rng.choice(["0.9", "1.1", "0.5"])))
        if item.valor_icms == icms(item.base_icms, item.aliquota_icms):
            item.valor_icms += Decimal("1.00")
    elif regra == "CST_CADASTRO":
        # Item tributado saiu como isento (CST 40): o ICMS deixou de ser destacado.
        item.cst, item.base_icms, item.aliquota_icms, item.valor_icms = "40", Decimal("0"), Decimal("0"), Decimal("0")
    elif regra == "CFOP_UF":
        item.cfop = ("6" if item.cfop[0] == "5" else "5") + item.cfop[1:]
    elif regra == "NCM_DIVERGENTE":
        outros = sorted({p[2] for p in PRODUTOS} - {item.ncm})
        item.ncm = rng.choice([item.ncm[:7], "00000000", rng.choice(outros)])
    elif regra == "TOTAL_DIVERGENTE":
        nota.ajuste_total = Decimal(rng.choice(["10.00", "-25.50", "100.00", "0.90"]))
    nota.erros.append((None if regra in {"TOTAL_DIVERGENTE", "CHAVE_DV"} else n + 1, regra))


def _xml(nota: Nota) -> ET.ElementTree:
    def sub(pai: ET.Element, tag: str, texto: object | None = None) -> ET.Element:
        el = ET.SubElement(pai, f"{{{NS}}}{tag}")
        if texto is not None:
            el.text = str(texto)
        return el

    dest = nota.destinatario
    # XML como sai do ERP, antes da transmissão: por isso não há assinatura nem protocolo.
    raiz = ET.Element(f"{{{NS}}}NFe")
    inf = sub(raiz, "infNFe")
    inf.set("Id", f"NFe{nota.chave}")
    inf.set("versao", "4.00")

    ide = sub(inf, "ide")
    for tag, valor in [
        ("cUF", UF_CODIGO[EMITENTE["uf"]]), ("cNF", nota.codigo_numerico), ("natOp", nota.natureza),
        ("mod", "55"), ("serie", "1"), ("nNF", nota.numero),
        ("dhEmi", nota.emissao.isoformat(timespec="seconds")), ("tpNF", "1"),
        ("idDest", "1" if dest.uf == EMITENTE["uf"] else "2"), ("tpEmis", "1"),
        ("cDV", nota.chave[-1]), ("tpAmb", "2"), ("finNFe", "4" if nota.natureza.startswith("Devolução") else "1"),
    ]:
        sub(ide, tag, valor)
    if nota.referencia:
        sub(sub(ide, "NFref"), "refNFe", nota.referencia)

    emit = sub(inf, "emit")
    sub(emit, "CNPJ", EMITENTE["cnpj"])
    sub(emit, "xNome", EMITENTE["nome"])
    end = sub(emit, "enderEmit")
    sub(end, "xMun", EMITENTE["municipio"])
    sub(end, "UF", EMITENTE["uf"])
    sub(emit, "IE", EMITENTE["ie"])
    sub(emit, "CRT", "3")

    dst = sub(inf, "dest")
    sub(dst, "CNPJ", dest.cnpj)
    sub(dst, "xNome", dest.nome)
    sub(sub(dst, "enderDest"), "UF", dest.uf)
    sub(dst, "indIEDest", "1")

    for n, item in enumerate(nota.itens, start=1):
        det = sub(inf, "det")
        det.set("nItem", str(n))
        prod = sub(det, "prod")
        for tag, valor in [
            ("cProd", item.codigo), ("xProd", item.descricao), ("NCM", item.ncm), ("CFOP", item.cfop),
            ("uCom", "UN"), ("qCom", f"{item.quantidade}.0000"), ("vUnCom", item.valor_unitario),
            ("vProd", item.valor_produto),
        ]:
            sub(prod, tag, valor)
        if item.valor_desconto:
            sub(prod, "vDesc", item.valor_desconto)
        grupo = sub(sub(sub(det, "imposto"), "ICMS"), f"ICMS{item.cst}")
        sub(grupo, "orig", item.origem)
        sub(grupo, "CST", item.cst)
        if item.cst == "00":
            sub(grupo, "modBC", "3")
            sub(grupo, "vBC", item.base_icms)
            sub(grupo, "pICMS", f"{item.aliquota_icms:.2f}")
            sub(grupo, "vICMS", item.valor_icms)

    produtos = sum((i.valor_produto for i in nota.itens), Decimal("0"))
    descontos = sum((i.valor_desconto for i in nota.itens), Decimal("0"))
    tot = sub(sub(inf, "total"), "ICMSTot")
    sub(tot, "vBC", sum((i.base_icms for i in nota.itens), Decimal("0")))
    sub(tot, "vICMS", sum((i.valor_icms for i in nota.itens), Decimal("0")))
    sub(tot, "vProd", produtos)
    sub(tot, "vDesc", descontos)
    sub(tot, "vNF", produtos - descontos + nota.ajuste_total)

    ET.indent(raiz)
    return ET.ElementTree(raiz)


def gerar(destino: Path, n_notas: int = 720, ano: int = 2025, semente: int = 2025,
          taxa_erro: float = 0.12) -> dict[str, int]:
    """Gera os XMLs, o cadastro de produtos, o de participantes e o gabarito de erros."""
    rng = random.Random(semente)
    pasta_xml = destino / "xml"
    pasta_xml.mkdir(parents=True, exist_ok=True)
    for antigo in pasta_xml.glob("*.xml"):
        antigo.unlink()

    clientes, fornecedores = _participantes(rng, 80)
    dias = [date(ano, 1, 1) + timedelta(d) for d in range((date(ano + 1, 1, 1) - date(ano, 1, 1)).days)]
    feriados = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)}
    dias_uteis = [d for d in dias if d.weekday() < 5 and (d.month, d.day) not in feriados]
    datas = sorted(
        datetime.combine(rng.choice(dias_uteis), datetime.min.time(), FUSO)
        + timedelta(hours=rng.randint(8, 17), minutes=rng.randint(0, 59))
        for _ in range(n_notas)
    )

    notas = []
    for numero, emissao in enumerate(datas, start=1):
        devolucao = rng.random() < 0.05
        dest = rng.choice(fornecedores if devolucao else clientes)
        nota = Nota(
            numero=numero,
            emissao=emissao,
            codigo_numerico=f"{rng.randrange(10**8):08d}",
            natureza="Devolução de compra para comercialização" if devolucao else "Venda de mercadoria",
            destinatario=dest,
            itens=_itens(rng, dest.uf, devolucao),
        )
        if devolucao:
            entrada = (emissao - timedelta(days=rng.randint(10, 60))).date()
            nota.referencia = montar_chave(dest.uf, entrada, dest.cnpj, 1, rng.randint(1000, 90000),
                                           f"{rng.randrange(10**8):08d}")
        _calcular_icms(nota)
        nota.chave = montar_chave(EMITENTE["uf"], emissao.date(), EMITENTE["cnpj"], 1, numero, nota.codigo_numerico)

        if devolucao and rng.random() < 0.35:
            nota.referencia = None
            nota.erros.append((None, "DEVOLUCAO_SEM_REF"))
        elif rng.random() < taxa_erro:
            _plantar_erro(rng, nota)
        if any(regra == "CHAVE_DV" for _, regra in nota.erros):
            nota.chave = nota.chave[:43] + str((int(nota.chave[43]) + rng.randint(1, 9)) % 10)

        _xml(nota).write(pasta_xml / f"{nota.chave}-nfe.xml", encoding="utf-8", xml_declaration=True)
        notas.append(nota)

    with open(destino / "cadastro_produtos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "descricao", "ncm", "origem", "cst", "categoria", "preco_tabela"])
        for codigo, descricao, ncm, origem, preco, categoria in PRODUTOS:
            w.writerow([codigo, descricao, ncm, origem, "00", categoria, preco])

    with open(destino / "cadastro_participantes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cnpj", "nome", "uf", "tipo"])
        for p in clientes + fornecedores:
            w.writerow([p.cnpj, p.nome, p.uf, p.tipo])

    with open(destino / "gabarito.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["chave", "item", "regra"])
        for nota in notas:
            for item, regra in nota.erros:
                w.writerow([nota.chave, item or "", regra])

    return {
        "notas": len(notas),
        "notas_com_erro": sum(1 for n in notas if n.erros),
        "devolucoes": sum(1 for n in notas if n.natureza.startswith("Devolução")),
    }
