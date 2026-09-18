# Referência: MCP – Mapa Comparativo de Preços

**Base legal:** Lei 14.133/2021, art. 23 | IN SEGES/ME nº 65/2021
**Gerador:** `scripts/mcp_processo.py`. Um `.xlsx` por processo, três abas, Arial 12 preto, sem
preenchimento colorido. Desenho em `docs/superpowers/specs/2026-09-18-mcp-preco-alvo-design.md`.

---

## O que é o MCP

O MCP é a planilha viva do processo: reúne os itens do pedido já normalizados, o preço de mercado
colhido na internet (com link da loja), o **preço-alvo** de cada item e o estado do processo.
É o **ponto de partida** — a pesquisa de preços, o DFD, o ETP e o TR saem dele.

O usuário edita o MCP diretamente no LibreOffice/Excel. O script cria, relê, aplica preços,
valida e carimba; não disputa a planilha com o usuário.

O MCP é o que o usuário **aprova**. A aprovação é o que autoriza as etapas seguintes: elas leem o
carimbo antes de tocar no processo e param se o MCP mudou depois de aprovado.

---

## As três abas

| Aba | Conteúdo | Quem preenche |
|---|---|---|
| ITENS | o mapa que o usuário edita e aprova | script + Claude + usuário |
| PROCESSO | NUP, objeto, datas, padrões do CMASM e o carimbo | usuário (o que muda) + script (carimbo) |
| FONTES | trilha de auditoria da IN 65/2021 | etapa da pesquisa de preços |

Estado do processo (aba PROCESSO, campo STATUS): `RASCUNHO` → `APROVADO` → `PESQUISADO`.
OM, UASG, local de entrega e foro vêm prontos de `docs_processo.CMASM`; o usuário digita apenas o
que muda entre processos (NUP, objeto, setor, responsável, CPF de compartilhamento, item do PCA).

---

## Aba ITENS — colunas e quem escreve cada uma

| Coluna | Quem escreve | Observação |
|---|---|---|
| Nº | script | numeração do pedido processado |
| DESCRIÇÃO (PEDIDO) | script (do pedido) | como o setor pediu; rastro de origem |
| DESCRIÇÃO (TR) | **Claude escreve, usuário aprova** | especificação por desempenho; **é a que vai para o TR** |
| UN, QTD | script (do pedido) / usuário | unidade e quantidade solicitadas pelo setor |
| PREÇO WEB, LOJA, LINK, DATA WEB | Claude (navegador) | um anúncio por item, com link; sem link não grava |
| OVERPRICE (%) | Claude sugere, usuário decide | padrão 30; 50 exige MOTIVO (frete, volume, urgência) |
| MOTIVO | usuário | justificativa do overprice fora do padrão |
| PREÇO-ALVO (R$) | **fórmula** | `=SE(PREÇO WEB="";"";PREÇO WEB*(1+OVERPRICE/100))` |
| UN OTIM., QTD OTIM. | script | otimização de embalagem do `srp_main` (250 un → 25 cx) |
| CATMAT, MEDIANA (R$) | **etapa da pesquisa** | vazias enquanto o MCP não for aprovado |
| Δ% ALVO | fórmula | mediana contra o alvo |
| STATUS | script | vazio, `PENDENTE` ou `ALVO DA PESQUISA` |
| OBS | script + livre | nota da identificação, conversão de embalagem, referência do catálogo local |

**Linha de grupo:** uma linha cujo Nº começa com `▶` (ex.: `▶ EQUIPAMENTO`) é cabeçalho de
categoria — ignorada na leitura, preservada na escrita. Linha totalmente vazia também é ignorada.

**Células de número em texto** (`R$ 12,50`, `1.234,56`) são convertidas na leitura pelo parser que
já existe (`precos_abertos._parse_preco_br`). Não é preciso "limpar" a planilha antes de reler.

---

## Cascata do preço

Para cada item, nesta ordem:

| # | Situação | O que acontece |
|---|---|---|
| a | **preço na loja** | Claude abre o anúncio, confere a especificação e preenche PREÇO WEB, LOJA, LINK e DATA WEB. Alvo = preço web × (1 + overprice%) |
| b | **sem preço na loja** | `coletar_pncp_texto(DESCRIÇÃO (TR))`: a **mediana vira o próprio preço-alvo, SEM overprice** — mediana é preço público praticado, já com frete e margem embutidos. STATUS recebe `ALVO DA PESQUISA` e a OBS registra de quantas contratações veio |
| c | **nenhum dos dois** | STATUS recebe `PENDENTE` |

Sem link não há gravação de preço de loja (`aplicar_precos_web` levanta erro): fonte de preço sem
origem verificável não vai aos autos. Preço novo sem loja apaga a loja anterior — loja velha ao
lado de preço novo mente.

Digitou o preço de loja depois, à mão? `aprovar()` reconcilia a linha antes de validar: o alvo
volta a ser fórmula viva, o STATUS de falta sai e a OBS perde o trecho da mediana. Linha com preço
não tem status de falta. O AVISO "preço de loja sem link" continua aparecendo — é ele que faz o
usuário notar a fonte faltando.

---

## O que bloqueia a aprovação

`validar_mcp` separa ERRO (impede) de AVISO (só informa). São **ERRO**:

- item com STATUS `PENDENTE` (sem preço de loja e sem mediana na pesquisa);
- item sem preço-alvo;
- item sem DESCRIÇÃO (TR);
- marca sem "ou equivalente" na DESCRIÇÃO (TR) (Lei 14.133, art. 41, I) ou tabela no texto;
- quantidade ausente, zero ou negativa;
- MCP sem nenhum item.

São **AVISO**: item sem unidade; item com preço de loja sem link.

---

## Carimbo e assinatura

`aprovar()` valida e grava na aba PROCESSO: `STATUS = APROVADO`, `APROVADO EM` (data/hora) e
`ASSINATURA ITENS` — hash SHA-256 (16 hex) das colunas que mudam o resultado do processo:

`DESCRIÇÃO (TR)` · `UN` · `QTD` · `PREÇO WEB` · `LOJA` · `LINK` · `OVERPRICE` · `PREÇO-ALVO`

LOJA e LINK entram porque a IN 65/2021 é feita de rastreabilidade: o link é a fonte auditável do
preço, e trocar o anúncio depois do carimbo troca a origem do número que foi assinado.
OBS, MOTIVO, GRUPO, CATMAT e MEDIANA ficam de fora — editá-los não invalida o carimbo (é por isso
que a etapa da pesquisa pode escrever CATMAT e MEDIANA num MCP já aprovado).

`conferir_aprovacao(dados)` devolve `(ok, motivo)` e é o que as etapas seguintes chamam antes de
tocar no processo: MCP não aprovado, ou assinatura que não bate, param a etapa com o pedido de
nova aprovação. Elas não seguem em silêncio.

---

## Comandos

```bash
P=skills/licitacao-publica/scripts/mcp_processo.py

python $P --arquivo MCP_ELETRICA_2026.xlsx --novo examples/pedido_exemplo.txt   # cria do pedido
python $P --arquivo MCP_ELETRICA_2026.xlsx                                       # estado + pendências
python $P --arquivo MCP_ELETRICA_2026.xlsx --pesquisa                            # alvo pelo PNCP (itens sem preço)
python $P --arquivo MCP_ELETRICA_2026.xlsx --aprovar                             # valida e carimba
```

`--aprovar` sai com código 1 e imprime a lista de erros quando não pode aprovar; sem `--novo` e sem
`--aprovar`, o script só relata (estado, nº de itens, PENDENTES e pendências).

Os preços de loja não têm CLI: quem os colhe é Claude, no navegador do usuário, e grava com
`aplicar_precos_web(caminho, {num: {"preco":…, "loja":…, "link":…, "data":…}})`.

---

## Regra de ouro

**A DESCRIÇÃO (TR) é do usuário.** Ela pode e deve ser melhorada na montagem do MCP (a partir do
pedido e da página do produto), mas **a etapa da pesquisa de preços escreve apenas CATMAT, MEDIANA
e a aba FONTES** — nunca altera a descrição em função da CATMAT encontrada. A CATMAT é chave de
busca; a especificação real do item é a do TR.

---

## Três armadilhas (não reintroduzir)

1. **O preço-alvo é fórmula, e fórmula nunca aberta no Excel não tem valor em cache** — o openpyxl
   devolve `None` para ela. Por isso `ler_mcp` abre o arquivo com `data_only=False` e **recalcula**
   o alvo a partir de PREÇO WEB e OVERPRICE em vez de confiar no cache; e a assinatura usa o
   **valor bruto da célula** (`_alvo_bruto`: a fórmula como texto, ou o literal gravado pela
   cascata), que é o que de fato está na planilha.
2. **`_cel(ws, l, c, None)` não apaga célula** — o `ws.cell(row, col, value=None)` do openpyxl
   ignora o `None` e mantém o conteúdo anterior. Para limpar coluna de linha já gravada, use
   `_apagar`, nunca `_cel`.
3. **O MCP nunca semeia preço.** Preço sem loja e sem link é chute, e chute vai aos autos. O
   script não inventa preço, não repete o preço de outro item e não aproveita o valor de
   referência do catálogo local — esse valor entra em OBS como pista para a pesquisa
   ("confirmar na internet"), jamais na coluna PREÇO WEB. Item não precificado fica `PENDENTE` e
   barra a aprovação.
