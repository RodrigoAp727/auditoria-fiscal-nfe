# Montando o painel no Power BI

Os CSVs de `dados/modelo/` já vêm no formato que o Power BI em português lê direto:
separador `;`, decimal com vírgula e datas `AAAA-MM-DD`. O passo a passo leva cerca de 40 minutos.

## 1. Importar as tabelas

**Página Inicial → Obter dados → Texto/CSV**, uma vez para cada arquivo de `dados/modelo/`:

| Arquivo | Papel no modelo |
| --- | --- |
| `fato_nota.csv` | uma linha por NF-e |
| `fato_item.csv` | uma linha por item de nota |
| `fato_inconsistencia.csv` | uma linha por erro encontrado |
| `dim_regra.csv` | as 8 regras, com gravidade e como corrigir |
| `dim_produto.csv` | cadastro fiscal dos produtos |
| `dim_participante.csv` | clientes e fornecedores |
| `dim_calendario.csv` | uma linha por dia |

Na janela de pré-visualização, confira se o delimitador é **ponto e vírgula** e clique em
**Transformar dados**. No Power Query:

- `data_emissao` e `data` → tipo **Data**;
- colunas `valor_*`, `base_icms`, `aliquota_*`, `icms_esperado`, `diferenca_icms` → **Número decimal fixo**;
- `chave`, `cnpj*`, `ncm`, `cfop`, `cst` e `id_item` → **Texto**, para não perder zeros à esquerda (a regra
  `NCM_DIVERGENTE` existe justamente por causa desse erro).

**Fechar e aplicar.**

## 2. Relacionamentos (modo de exibição de Modelo)

Todos de muitos para um, com filtro em direção única:

```
fato_nota[data_emissao]          → dim_calendario[data]
fato_nota[cnpj_destinatario]     → dim_participante[cnpj]
fato_item[chave]                 → fato_nota[chave]
fato_item[cod_produto]           → dim_produto[cod_produto]
fato_inconsistencia[chave]       → fato_nota[chave]
fato_inconsistencia[regra]       → dim_regra[regra]
```

Depois:

- selecione `dim_calendario` → **Marcar como tabela de datas** (coluna `data`);
- em `dim_calendario`, classifique `nome_mes` pela coluna `mes`;
- em `dim_regra`, classifique `gravidade` por `ordem_gravidade`;
- crie uma tabela vazia `_Medidas` (**Inserir dados** → OK) para guardar as medidas.

## 3. Medidas

Cole cada medida de [`medidas.dax`](medidas.dax) em **Nova medida**, dentro de `_Medidas`. Formatos:

- `Valor Faturado`, `ICMS Destacado`, `ICMS em Risco`: moeda R$, 2 casas;
- medidas com `%`: porcentagem, 1 casa.

## 4. Tema

**Exibição → Temas → Procurar temas** → `powerbi/tema-auditoria.json`. Ele aplica as cores do
painel web (verde-petróleo para o normal, laranja para o risco).

## 5. Páginas sugeridas

**Página 1: Visão geral**

- Cartão com a medida `Título do Recorte` no topo e outro com `Resumo do Recorte` (texto que muda com os filtros).
- 4 cartões: `Notas Auditadas`, `% Notas com Inconsistência`, `ICMS em Risco`, `Rejeições Evitadas`.
- Segmentações: `dim_calendario[nome_mes]`, `fato_nota[uf_destino]`, `dim_regra[quem_pegaria]`.
- Barras horizontais: eixo `dim_regra[nome]`, valor `Achados`, cor por `dim_regra[gravidade]`.
- Colunas + linha: eixo `dim_calendario[mes_abrev]`, colunas `Notas Auditadas` e `Notas com Inconsistência`,
  linha `% Notas com Inconsistência`.
- Mapa preenchido (ou barras): `fato_nota[uf_destino]` × `ICMS em Risco`.

**Página 2: Achados**

- Tabela: `fato_nota[numero]`, `fato_nota[data_emissao]`, `dim_participante[nome]`, `fato_nota[uf_destino]`,
  `dim_regra[nome]`, `dim_regra[gravidade]`, `fato_inconsistencia[detalhe]`, `ICMS em Risco`.
- Formatação condicional em `ICMS em Risco` (barras de dados laranja).

**Página 3: Detalhe da nota (drill-through)**

- Em **Detalhamento**, arraste `fato_nota[chave]`.
- Tabela com os itens (`fato_item`): produto, NCM, CFOP, CST, base, alíquota destacada × esperada,
  ICMS destacado × esperado.
- Cartão com `dim_regra[como_corrigir]`.
- Na página 2, clique com o botão direito numa linha → **Detalhamento → Detalhe da nota**.

**Dica de tooltip:** crie uma página de dica de ferramenta com `dim_regra[descricao]` e
`dim_regra[como_corrigir]` e associe ao gráfico de barras por regra.

## 6. Publicar no portfólio

Salve como `powerbi/auditoria-fiscal.pbix`, exporte em PDF (**Arquivo → Exportar → PDF**) e salve
prints das páginas em `docs/`. Publicar na web exige licença paga, por isso o painel interativo
público deste projeto é a versão web (`site/index.html`).
