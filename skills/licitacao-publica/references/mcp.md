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
| OVERPRICE (%) | Claude sugere, usuário decide | padrão 30; o script não confere MOTIVO em nível nenhum — outro percentual é decisão do usuário, e o MOTIVO é para quem lê os autos |
| MOTIVO | usuário | justificativa do overprice fora do padrão; nada no script o exige |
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

**Linha cujo alvo veio da mediana fica SEM `OVERPRICE` e sem `MOTIVO`** — a mediana é o alvo
inteiro, e as duas colunas preenchidas ao lado de um alvo que não vem delas mentem para quem lê a
planilha. O padrão 30 volta sozinho na linha quando entra preço de loja (senão a fórmula calcularia
preço × (1 + vazio) = preço, enquanto a leitura aplica os 30%).

### O que a leitura recusa (a planilha se defende da edição manual)

| Situação na planilha | O que acontece |
|---|---|
| coluna inserida, removida ou renomeada na aba ITENS | **recusa**: a linha 1 é conferida contra as colunas esperadas antes de ler qualquer item. Sem a conferência, tudo desloca em silêncio — o preço vira o texto da loja, a loja vira o link |
| dois itens com o mesmo `Nº` (linha copiada e não renumerada) | `validar_mcp` acusa **ERRO** com as linhas; `aplicar_precos_web` **recusa** gravar preço nesse número — gravaria o mesmo preço nas duas linhas e um item iria aos autos com o preço do outro |
| quantidade fracionária no pedido (`2,7`) | **recusa** nomeando o item: quantidade de processo é inteira. Vírgula é decimal (`2,0` = 2); arredondar por conta própria mudaria o que o setor pediu |
| planilha aberta no LibreOffice na hora de gravar | **recusa** com "o arquivo está aberto em outro programa: feche a planilha … e repita o comando" — nunca o `PermissionError: [Errno 13]` cru |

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

Chegando o preço de loja numa linha que já tinha alvo pela mediana, a própria `aplicar_precos_web`
desfaz o rastro da pesquisa — **não é preciso `--aprovar`**: o alvo volta a ser fórmula viva, o
`OVERPRICE` padrão volta à linha, o STATUS de falta (`ALVO DA PESQUISA` ou `PENDENTE`) sai e a OBS
perde o trecho "alvo pela mediana …, sem preço de mercado". Linha com preço não tem status de falta.

Digitou o preço de loja direto no LibreOffice, sem passar pelo script? `aprovar()` reconcilia a
linha antes de validar, com a mesma limpeza e pela mesma função — as duas vias não discordam. O
AVISO "preço de loja sem link" continua aparecendo nos dois casos: é ele que faz o usuário notar a
fonte faltando.

---

## O que bloqueia a aprovação

`validar_mcp` separa ERRO (impede) de AVISO (só informa). São **ERRO**:

- item com STATUS `PENDENTE` (sem preço de loja e sem mediana na pesquisa);
- item sem preço-alvo;
- item sem DESCRIÇÃO (TR);
- marca sem "ou equivalente" na DESCRIÇÃO (TR) (Lei 14.133, art. 41, I) ou tabela no texto;
- quantidade ausente, zero ou negativa;
- `Nº` repetido em mais de uma linha;
- MCP sem nenhum item.

São **AVISO**: item sem unidade; item com preço de loja sem link.

---

## Carimbo e assinatura

`aprovar()` valida e grava na aba PROCESSO: `STATUS = APROVADO`, `APROVADO EM` (data/hora) e
`ASSINATURA ITENS` — hash SHA-256 (16 hex) das colunas que mudam o resultado do processo:

`DESCRIÇÃO (TR)` · `UN` · `QTD` · `UN OTIM.` · `QTD OTIM.` · `PREÇO WEB` · `LOJA` · `LINK` ·
`OVERPRICE` · `PREÇO-ALVO`

LOJA e LINK entram porque a IN 65/2021 é feita de rastreabilidade: o link é a fonte auditável do
preço, e trocar o anúncio depois do carimbo troca a origem do número que foi assinado.

UN OTIM. e QTD OTIM. entram porque são elas que mandam: `pesquisa_compras.corpo_do_item` lhes dá
**precedência** sobre UN e QTD ao montar o que é POSTado no Compras.gov. Fora da assinatura,
editá-las depois do carimbo mudava a quantidade e a embalagem que iam para o registro do governo
sem invalidar a aprovação. E o par é indivisível: QTD OTIM. preenchida com UN OTIM. vazia é
**recusa** na montagem do item — 3 na embalagem do pedido são 3 peças onde deviam ir 3 caixas.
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
python $P --arquivo MCP_ELETRICA_2026.xlsx --status                              # o mesmo relatório, explícito
python $P --arquivo MCP_ELETRICA_2026.xlsx --pesquisa                            # alvo pelo PNCP (itens sem preço)
python $P --arquivo MCP_ELETRICA_2026.xlsx --aprovar                             # valida e carimba
python $P --arquivo MCP_ELETRICA_2026.xlsx --novo pedido.txt --forcar            # recria do zero (apaga o MCP atual)
```

`--novo` **recusa arquivo existente**: criar por cima apagaria as descrições trabalhadas, o NUP, os
preços com link e o carimbo de aprovação — e o comando sairia com sucesso, sem sinal nenhum. Para o
caso deliberado existe `--forcar`, que tem de ser dito com todas as letras.

`--aprovar` sai com código 1 e imprime a lista de erros quando não pode aprovar. Sem `--novo` e sem
`--aprovar`, o script só relata (estado, nº de itens, PENDENTES e pendências); `--status` pede esse
mesmo relatório explicitamente e, junto com `--novo` ou `--aprovar`, faz o relatório sair **depois**
da ação.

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

---

## Etapa 3 — a cotação no Compras.gov

Com o MCP **aprovado**, o ciclo `pesquisa_compras.py` leva a planilha para a conta real do usuário
no Pesquisa de Preços e devolve CATMAT e mediana oficiais para o MCP.

```bash
P=skills/licitacao-publica/scripts
python $P/compras_sessao.py --capturar                       # token do navegador, vale 600 s
python $P/pesquisa_compras.py --arquivo MCP_ELETRICA_2026.xlsx --criar
python $P/pesquisa_compras.py --arquivo MCP_ELETRICA_2026.xlsx --continuar
python $P/pesquisa_compras.py --arquivo MCP_ELETRICA_2026.xlsx --status
python $P/pesquisa_compras.py --arquivo MCP_ELETRICA_2026.xlsx --painel
```

### O token acaba no meio — isso é o funcionamento normal

O Bearer do Compras.gov vive **600 s (10 min)** e não há rota de renovação conhecida
(`compras_sessao.py --renovar` existe só para testar candidatas, e nenhuma responde 200). Uma lista
de 80 itens não cabe numa captura: o ciclo **para de propósito** antes de começar um item para o
qual não tem folga de token (90 s), sincroniza o que já cotou e sai com o recado de capturar de
novo. **Não é falha, e nada se perde** — capture o token outra vez e rode `--continuar`.

O que torna isso possível é o **livro-razão** `<MCP>.cotacao.json`, ao lado da planilha: ele guarda
o número da cotação, o id de cada item no sistema e a etapa em que cada um parou. Nunca apague o
razão de uma cotação já aberta — sem ele o `--criar` abriria uma cotação **nova** na conta do
usuário, duplicando os itens no registro do governo. (`--continuar` sem razão recusa rodar por esse
motivo; `--criar` sobre razão existente apenas retoma.)

`--status` lê o razão do disco: **não toca na rede e não pede token**. É o comando para olhar dias
depois em que pé está a cotação.

### `--painel` — a revisão numa página

`--painel` escreve `<MCP>.painel.html` ao lado da planilha e sai. Também **não toca na rede e não
pede token**: abre o razão e o `.xlsx`, junta os dois e mostra item a item a descrição (TR), a
unidade e a quantidade **que foram para a cotação** (as colunas OTIM. quando preenchidas), o
preço-alvo, o CATMAT, a mediana, o Δ%, quantas fontes compõem a mediana e o que precisa de gente —
com filtro por situação, busca e link para a cotação no Compras.gov.

É a mesma informação do terminal em forma de tabela, e para uma lista de 3 itens o terminal basta.
Vale a pena num MCP de 40 ou 80 linhas, onde o bloco `A REVISAR` nomeia oito itens e o olho tem de
achar cada um deles.

**A página não calcula nada.** Situação, mediana, Δ%, observação e o bloco `A REVISAR` saem prontos
de `dados_do_painel`, que chama as mesmas funções do relatório (`_resultado_do_item`,
`_fora_da_tolerancia`, `_a_revisar`). O JavaScript filtra, ordena e desenha. Uma segunda
implementação da regra em JS poria painel e terminal para discordar sobre o que concluir — sobre
registro oficial de pesquisa de preços.

O painel avisa em vermelho, no topo, quando a assinatura do MCP na planilha **não bate** com a
gravada no razão: a descrição e o preço-alvo na tela não seriam os que foram cotados. Planilha
aberta no LibreOffice ou apagada não derruba a página — sai o aviso e o razão sozinho ainda mostra
mediana e Δ%. Linha que não dá para cotar (sem DESCRIÇÃO (TR), por exemplo) aparece nomeada, em vez
de interromper a leitura.

O arquivo é autocontido: nenhum `<script src>`, nenhuma folha de estilo de fora. Abre por duplo
clique numa máquina da OM sem internet, e imprime.

### O que o script faz

- cria a cotação, grava título e NUP, e lança a lista inteira de itens do MCP;
- testa os candidatos de CATMAT **no próprio item** (o do MCP primeiro, depois os sugeridos pela
  descrição) e fica com o primeiro que traz preço na faixa do preço-alvo;
- busca as compras homologadas, lança o preço de internet do MCP como **fonte manual** de Sítios
  Eletrônicos Especializados (IN SEGES/ME 65/2021, art. 5º III, com o link da loja em `referencia`);
- compõe a mediana pelos extremos até chegar perto do preço-alvo, fixa o método MEDIANA e manda
  recalcular;
- grava CATMAT e mediana de volta no MCP (STATUS `COTADO`, ou `PENDENTE` quando nenhum candidato
  deu preço na faixa), preservando o resto da OBS da linha;
- ao fim, lê o valor total e baixa `<MCP>.cotacao.pdf` ao lado da planilha.

### O que o script NÃO faz

**Não conclui a cotação.** Concluir é ato do usuário, na tela do Compras.gov, depois de revisar o
relatório item a item. O script para no rascunho pronto e diz isso. Ele também nunca exclui preço
(só desliga pelo checkbox "Compor", que é reversível e não exige justificativa) e nunca reescreve a
DESCRIÇÃO (TR).

### Como ler o relatório

A tabela sai com uma linha por item — `item · CATMAT · mediana · Δ% · observação` — e termina num
bloco **A REVISAR** que nomeia o que precisa de gente. Duas coisas diferentes chegam ali, e as duas
são suas:

- **item PENDENTE (sem mediana)**: nenhum CATMAT candidato deu preço na faixa. Não há preço de
  pesquisa para essa linha; resolva na tela, escolhendo o CATMAT à mão.
- **item com Δ% fora da tolerância (10%)**: tem mediana, mas ela não se parece com o preço-alvo. O
  `aviso` **não** pega esse caso — ele só marca a composição que desceu a 2 fontes —, então quem
  denuncia é o Δ%. Olhe se o CATMAT aceito é mesmo o artigo certo.

Uma armadilha própria do PENDENTE: **o item continua com um CATMAT no sistema do governo**, o
último que o backend aceitou antes de ser recusado por preço. O razão guarda os dois números
separados (`catmat` = o aceito pelo ciclo, `None`; `catmat_no_sistema` = o que ficou lá), e a OBS da
linha diz qual é. Não presuma que o campo está vazio na tela.

Se o fecho avisar que **há item sem método de cálculo**, não conclua: item sem método não entra no
valor total da cotação, e concluir assim entrega pesquisa pela metade.

### Quando o MCP tem item que não dá para cotar

O ciclo para antes de escrever qualquer coisa e a CLI relê a planilha para listar **todos** os itens
defeituosos de uma vez, pela linha do Excel — item sem DESCRIÇÃO (TR), sem quantidade, com preço de
loja zerado ou não numérico. Conserte as linhas e rode `--continuar`: o que já entrou na cotação não
é refeito.
