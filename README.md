# Auditoria Fiscal de NF-e

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Testes](https://img.shields.io/badge/testes-19%20passando-0f766e)
![Power BI](https://img.shields.io/badge/Power%20BI-modelo%20pronto-F2C811?logo=powerbi&logoColor=black)
![Dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-0f766e)

Um robô que lê o XML de notas fiscais eletrônicas, confere **8 regras fiscais de ICMS** e calcula
quanto imposto está em risco de autuação. O resultado vira um **painel web interativo** e um modelo
pronto para o **Power BI**.

**[▶ Abrir o painel interativo](site/index.html)** · [Guia do Power BI](powerbi/GUIA.md) · [Exemplos de XML](exemplos/)

![Painel de auditoria fiscal](docs/painel.png)

## O problema

Em um escritório fiscal, conferir nota por nota é inviável. Os erros que mais custam são justamente
os que **a SEFAZ não barra**: a nota é autorizada com a alíquota ou o CST errado, e o problema só
aparece anos depois, numa fiscalização, com multa e juros. Já os erros que a SEFAZ barra geram
rejeição e retrabalho na hora de faturar.

Este projeto automatiza essa conferência sobre o XML que o ERP gera **antes da transmissão** e
separa as duas coisas: o que seria rejeitado (retrabalho evitado) e o que passaria (risco de autuação).

## Resultado

Em 720 NF-e de um ano de uma distribuidora fictícia (R$ 9 milhões em notas, R$ 1 milhão de ICMS destacado):

| | |
| --- | --- |
| Notas com ao menos um erro | **105 (14,6%)** |
| ICMS em risco de autuação | **R$ 11.688,60** |
| Notas que a SEFAZ rejeitaria | **57**, corrigidas antes de transmitir |
| Erros plantados encontrados | **105 de 105, sem nenhum falso positivo** |

Os dados são fictícios e trazem erros plantados de propósito. O gerador grava um gabarito, e um teste
automatizado prova que o auditor encontra **todos** os erros sem apontar nenhuma nota correta.

## As 8 regras

| Regra | O que verifica | Quem pegaria |
| --- | --- | --- |
| Alíquota de ICMS incorreta | 18% interna em SP; 7% ou 12% interestadual (Res. Senado 22/1989); 4% para importado (Res. Senado 13/2012) | Só a fiscalização |
| CST diferente do cadastro | Item tributado que saiu como isento, comparado ao cadastro fiscal do produto | Só a fiscalização |
| NCM inválido ou divergente | NCM com 7 dígitos (o zero à esquerda que some no Excel), genérico ou diferente do cadastro | Só a fiscalização |
| Valor do ICMS não confere | ICMS ≠ base × alíquota, com tolerância de 1 centavo | SEFAZ (rejeição) |
| CFOP incompatível com o destino | CFOP 5xxx para outro estado ou 6xxx para o mesmo estado | SEFAZ (rejeição) |
| Devolução sem nota referenciada | CFOP de devolução sem a chave da NF-e de origem | SEFAZ (rejeição) |
| Total da nota não fecha | Soma dos itens ou produtos − descontos diferente do total | SEFAZ (rejeição) |
| Chave de acesso inválida | Dígito verificador da chave (módulo 11) | SEFAZ (rejeição) |

O **valor em risco** é a diferença entre o ICMS que deveria ter sido destacado e o que foi destacado,
calculada só para os erros que a SEFAZ deixa passar.

## Como funciona

```
gerar.py      720 XMLs no leiaute NF-e 4.00 + cadastro de produtos + gabarito de erros
   │
ler.py        lê cada XML (ElementTree, namespace do Portal da NF-e) → notas e itens
   │
auditar.py    aplica as 8 regras usando o cadastro e a tabela de alíquotas
   │
exportar.py   modelo em estrela em CSV (padrão brasileiro) → Power BI
painel.py     painel web de um arquivo só, com filtros, gráficos e resumo escrito
```

Tudo em Python puro, sem nenhuma dependência para rodar: só a biblioteca padrão e `Decimal` para os
valores em dinheiro (arredondamento meio para cima, como no destaque do imposto).

## O painel

- **Filtros** por mês, UF de destino e tipo de risco, que atualizam tudo ao mesmo tempo.
- **Resumo escrito** que se reescreve conforme o recorte ("Em maio, nas notas para MG, …").
- Clique numa **barra de regra** para filtrar a lista de achados; clique num **estado** para filtrar o painel.
- Cada achado abre um painel lateral com o detalhe, **como corrigir** e quem pegaria o erro.
- Tema claro e escuro, e funciona no celular.

## Power BI

`dados/modelo/` tem o modelo em estrela pronto: 3 fatos (notas, itens, inconsistências) e 4 dimensões
(regras, produtos, participantes, calendário). Em [`powerbi/`](powerbi/) estão as **16 medidas DAX**
(com inteligência de tempo e um resumo em texto dinâmico), um tema de cores e o
[guia de montagem](powerbi/GUIA.md) com relacionamentos, páginas e drill-through.

## Como rodar

```bash
python -m auditoria          # gera as notas, audita e grava o modelo e o painel
python -m pytest             # 19 testes (pip install pytest)
```

Depois abra `site/index.html` no navegador. Para auditar XMLs reais, coloque-os em
`dados/entrada/xml/`, ajuste `dados/entrada/cadastro_produtos.csv` e rode `python -m auditoria auditar`.

## Simplificações assumidas

Para manter o foco nas regras de auditoria, o cenário fictício é o de uma distribuidora de SP no
regime normal, vendendo só para contribuintes do ICMS:

- sem substituição tributária, DIFAL ou benefícios fiscais estaduais;
- todos os produtos com CST 00 no cadastro e alíquota interna geral de 18%;
- XML com os grupos do leiaute usados na auditoria (sem PIS/COFINS, transporte e pagamento).

## Próximos passos

- PIS/COFINS com a exclusão do ICMS da base (Tema 69 do STF).
- Substituição tributária e DIFAL para não contribuinte.
- Leitura de XMLs de entrada para cruzar o crédito de ICMS.

## Autor

**Rodrigo Campos**: dados aplicados ao fiscal e tributário, com a vivência da rotina fiscal de mais
de 300 empresas. [LinkedIn](https://www.linkedin.com/in/rodrigo-aparecido-397a0b154/) ·
[Radar de Empresas BR](https://radar-empresas-br.netlify.app), outro projeto de dados.
