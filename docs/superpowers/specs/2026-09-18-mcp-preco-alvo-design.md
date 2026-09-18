# MCP e preço-alvo — mapa comparativo com preço de internet (etapas 1 e 2)

Data: 2026-09-18 · Status: aprovado no desenho, pendente de plano de implementação

## Objetivo

Produzir e manter o **Mapa Comparativo de Preços (MCP)** de um processo: itens com preço de
mercado colhido na internet (com link da loja), descrição em formato de licitação, overprice por
item e **preço-alvo** — e travar esse conteúdo com uma aprovação do usuário, que é o que autoriza
as etapas seguintes.

Escopo desta spec: **etapas 1 e 2**. As etapas 3 (criar a pesquisa no Compras.gov e sincronizar
CATMAT/mediana) e 4 (DFD/ETP/TR) têm specs próprias; aqui ficam apenas os ganchos que elas usam.

## Contexto

Já existe e será reaproveitado:

- `srp_main.processar_pedido` — normalização de itens, consolidação de duplicatas e **otimização de
  embalagem** (item vira PCT/100, CX/5…);
- `precos_abertos.coletar_pncp_texto` (PRECO-01) — acha contratação pelo **texto** do item, sem CATMAT;
- `docs_processo` — validação de marca sem "ou equivalente" (art. 41, I) e o padrão Arial 12 preto;
- os formatos que o usuário já usa: `SRP_MAPA_v2.xlsx` e `Template_Pesquisa_Precos_CMASM.xlsx`.

## Abordagem

**Planilha viva.** Um script Python (`mcp_processo.py`) cria e relê um `.xlsx` por processo. O preço-alvo
é **fórmula do Excel**, não valor calculado: mexer no overprice recalcula o alvo sem rodar nada.
Descartadas: pipeline com JSON canônico (quebra a edição direta na planilha, que é o instrumento de
trabalho do usuário) e ferramenta HTML (duplicaria em JavaScript a regra de negócio já testada em
Python — duplicação que a Fase 1 do projeto gastou tempo eliminando).

## Estrutura do arquivo

`MCP_<objeto>_<ano>.xlsx`, três abas, Arial 12 preto, sem preenchimento colorido.

### Aba ITENS

| Coluna | Quem escreve | Observação |
|---|---|---|
| Nº, GRUPO | script / pedido | GRUPO é o cabeçalho de categoria ("▶ EQUIPAMENTO") |
| DESCRIÇÃO (PEDIDO) | requisitante | como veio, inclusive link de anúncio; rastro de origem |
| DESCRIÇÃO (TR) | Claude escreve, usuário aprova | especificação por desempenho; **é a que vai para o TR** |
| UN, QTD | pedido / usuário | quantidade solicitada |
| PREÇO WEB, LOJA, LINK, DATA WEB | Claude (via Chrome) | um link por item; segunda opção vai em OBS |
| OVERPRICE (%), MOTIVO | Claude sugere, usuário decide | padrão 30%; 50% com motivo (frete, volume, urgência) |
| PREÇO-ALVO (R$) | **fórmula** | `=PREÇO WEB*(1+OVERPRICE)` |
| UN OTIM., QTD OTIM. | script | otimização de embalagem do `srp_main` |
| CATMAT, MEDIANA, Δ% ALVO | **etapa 3** | vazias nesta etapa; Δ% é fórmula (mediana vs alvo) |
| STATUS | script | vazio, `PENDENTE` ou `ALVO DA PESQUISA` |
| OBS | livre | |

### Aba PROCESSO

NUP, objeto, tipo (SRP/dispensa/pregão), modalidade, setor requisitante, responsável, CPF para
compartilhamento no Compras.gov, item do PCA, datas, e o estado do processo:
`RASCUNHO` → `APROVADO` → `PESQUISADO`.

Padrões do CMASM preenchidos automaticamente (UASG 744030, nome da OM, endereço de entrega,
foro); o usuário digita apenas o que muda entre processos. A etapa 4 lê esta aba para o cabeçalho
do DFD/ETP/TR.

Campos do carimbo de aprovação: `aprovado_em` (data/hora) e `assinatura_itens` — hash das colunas
que mudam o resultado do processo: DESCRIÇÃO (TR), UN, QTD, PREÇO WEB, OVERPRICE e PREÇO-ALVO.
Editar OBS, MOTIVO ou GRUPO depois da aprovação não invalida o carimbo.

### Aba FONTES

A trilha de auditoria da IN 65/2021 que `srp_main.salvar_auditoria`/`_aba_fontes` já produzem.
Preenchida na etapa 3.

## Fluxo

### Etapa 1 — montar o MCP

1. Entrada: pedido em texto, planilha do requisitante ou lista colada.
2. `processar_pedido` normaliza, consolida duplicatas e otimiza embalagem.
3. Para cada item, em cascata:
   a. **preço na loja** — Claude busca o produto e abre os anúncios no Chrome do usuário, lê preço
      e características e preenche PREÇO WEB, LOJA, LINK, DATA WEB. Escolhe o anúncio cuja
      especificação atende ao pedido, com preço visível na página e loja identificável; havendo
      empate, o menor preço. Anúncio sem especificação conferível não serve de fonte.
   b. **sem preço na loja** — `coletar_pncp_texto(DESCRIÇÃO (TR))`: a mediana vira **o próprio
      preço-alvo**, sem overprice (mediana já é preço público praticado, com frete e margem
      embutidos), e STATUS recebe `ALVO DA PESQUISA`;
   c. **nenhum dos dois** — STATUS recebe `PENDENTE`.
4. Claude escreve a DESCRIÇÃO (TR) a partir do anúncio aberto e da norma aplicável: por desempenho,
   sem marca exclusiva (ou com "ou equivalente/superior").

### Etapa 2 — preço-alvo e aprovação

1. Claude sugere OVERPRICE e MOTIVO; o PREÇO-ALVO é fórmula.
2. O usuário edita o que quiser na planilha (valores, unidades, quantidades, descrições, overprice).
3. O usuário diz "aprovado"; o script relê a planilha, valida e carimba a aba PROCESSO
   (`APROVADO`, data/hora e `assinatura_itens`).

## Regras que o código precisa respeitar

- **A descrição é do usuário; o CATMAT é chave de busca.** A DESCRIÇÃO (TR) pode e deve ser melhorada
  na etapa 1 (a partir do pedido e da página do produto). O que é proibido é alterá-la em função do
  CATMAT achado na pesquisa de preços — a etapa 3 escreve apenas CATMAT, MEDIANA e a aba FONTES.
- **Preço-alvo é fórmula viva**, nunca valor congelado.
- **Bloqueiam a aprovação**: item com STATUS `PENDENTE`; item sem preço-alvo; marca sem
  "ou equivalente" na DESCRIÇÃO (TR); QTD ausente ou não numérica.
- **Alteração após o carimbo**: se a assinatura do conteúdo não bater, as etapas seguintes avisam
  que o MCP mudou depois de aprovado e pedem nova aprovação. Elas não seguem em silêncio.
- **Nada de chute**: item não precificado fica `PENDENTE`; o script nunca inventa preço nem repete o
  preço de outro item.

## Erros previstos

| Situação | Comportamento |
|---|---|
| Loja não abre, bloqueia ou não tem preço visível | tenta a próxima loja; esgotado, cai para a busca no PNCP |
| Chrome indisponível | avisa e segue: todos os itens vão para a cascata b/c |
| Busca no PNCP sem resultado | STATUS `PENDENTE` |
| Planilha aberta no LibreOffice na hora de escrever | erro claro pedindo para fechar o arquivo |
| Célula de número com texto ("R$ 12,50", "12,50") | converte pelo parser que já existe (`_parse_preco_br`) |
| Linha de grupo ("▶ …") | ignorada na leitura, preservada na escrita |

## Testes

Sem rede e sem navegador (leitura de loja simulada):

- ida e volta da planilha: escreve, o usuário "edita", relê e os valores batem;
- preço-alvo com overprice por item, inclusive edição do overprice;
- cascata: preço web → mediana do PNCP (vira alvo, sem overprice, STATUS `ALVO DA PESQUISA`) →
  `PENDENTE`;
- cada bloqueio de aprovação (pendente, sem alvo, marca sem equivalente, qtd inválida);
- carimbo e detecção de alteração posterior;
- formatação: Arial 12, preto, sem preenchimento (mesmo teste já usado na planilha do processo);
- linha de grupo e célula com número em texto.

## Fora do escopo

- Etapa 3 (login no Compras.gov, criação da pesquisa, sincronização de CATMAT e mediana).
- Etapa 4 (geração do DFD/ETP/TR a partir do MCP e da aba PROCESSO).
- Correção do `compor_mediana` para o método real (manter o máximo de fontes e desabilitar pelos
  extremos até a mediana se aproximar do alvo): é independente desta spec e será feita à parte.
