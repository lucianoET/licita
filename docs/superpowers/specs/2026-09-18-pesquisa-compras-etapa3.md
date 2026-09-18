# Ciclo MCP → Cotação no Compras.gov → MCP (etapa 3)

Data: 2026-09-18 · Status: desenho aprovado, pendente de plano de implementação
Revisão 2: a composição não é exclusão com justificativa — é o toggle "Compor".

## Objetivo

Fechar o ciclo entre o mapa aprovado e a pesquisa oficial:

```
MCP aprovado  ->  cotação no Compras.gov  ->  MCP com CATMAT e mediana da pesquisa
```

O MCP entra com descrição, unidade, quantidade, preço de internet e preço-alvo. A cotação
devolve CATMAT e mediana oficiais. Só isso. A justificativa do processo e a metodologia de
pesquisa vivem em documento próprio do usuário — **esta etapa não escreve texto de
justificativa**.

O que nunca muda: a descrição é a do usuário (coluna DESCRIÇÃO (TR)). O CATMAT da pesquisa
não reescreve a descrição.

## O que o sistema permite (contrato + bundle, 2026-09-18)

Contrato em `docs/serpro_pesqpreco_openapi.json`; rótulos de combo lidos do bundle do
frontend. Resumo em `docs/apis_governo.md` §5. Quatro fatos decidiram o desenho:

1. **Trocar o CATMAT de um item é uma chamada**
   (`PUT /v1/itens-cotacao/{idItem}/{catmat}/{tipo}`). Testar candidato não cria nem exclui
   item — a cotação não acumula lixo.
2. **Tirar preço da composição é um toggle, não uma exclusão.**
   `PUT /v1/itens-cotacao-fonte/{idFonte}` com um **booleano puro** no corpo é o checkbox
   "Compor" da tela: reversível, sem motivo, sem justificativa. (O `DELETE` com motivo 1..7
   é "Excluir Preço", ato diferente e mais pesado — este fluxo não usa.)
3. **O preço de internet entra como fonte `S`** — Sítios Eletrônicos Especializados,
   IN 65/2021 art. 5º III. Mapa letra→inciso lido do próprio frontend.
4. **Não há rota de renovação de token.** Janela de 10 min por captura — o pipeline é
   reentrante por projeto, não uma corrida.

## Abordagem

`pesquisa_compras.py` lê o MCP aprovado, executa o ciclo e grava o progresso num
**livro-razão** ao lado da planilha. Qualquer interrupção (token vencido, rede, Ctrl-C)
retoma de onde parou, sem refazer nem duplicar o que já entrou no sistema do governo.

Descartado: guardar `idItemCotacao` numa coluna do MCP. A planilha é o instrumento de
trabalho do usuário, aberta e editada durante o processo; misturar identificador de sistema
com conteúdo revisável convida a inconsistência e mexe num esquema de 19 colunas já testado.

### Livro-razão `<mcp>.cotacao.json`

```
assinatura_mcp  assinatura_itens() do MCP quando a cotação começou
id_cotacao      criado uma vez
itens           { "<nº>": { id_item, catmat, candidatos_testados[], id_fonte_manual,
                            fontes[], composicao[], mediana, etapa } }
```

Se a assinatura do MCP mudar depois do início, o script **para** e aponta a diferença:
continuar sobre um MCP alterado produz cotação que não corresponde ao mapa aprovado.

## O ciclo

Nada é escrito no Compras.gov sem `conferir_aprovacao()` do MCP passar.

```
0. sessão   Sessao.do_arquivo(); sem token válido -> orienta --capturar e sai 1

IDA — MCP para a cotação
1. POST /v1/cotacoes                                   -> id_cotacao
   PUT  /v1/cotacoes/{id}/informacoes-basicas          titulo = objeto, observacao = NUP
2. POST /v1/itens-cotacao/cotacao/{id}   [lista inteira do MCP]
   codigo = CATMAT do MCP (se houver) · descricao = DESCRIÇÃO (TR) · tipo = M
   quantidade e unidade = as otimizadas                -> id_item por linha
3. por item, para cada candidato de CATMAT:
   PUT  /v1/itens-cotacao/{idItem}/{catmat}/M
   POST /v1/itens-cotacao-fonte-compra/item-cotacao/{idItem}   FiltroPesquisaComprasDTO
   GET  /v1/itens-cotacao-fonte/item-cotacao/{idItem}          -> fontes
   aceita o candidato se houver preço na faixa do alvo (mesma faixa de
   precos_abertos.compor_mediana: [alvo/3, alvo*3]); senão, próximo candidato
4. POST /v1/itens-cotacao-fonte-manual/item-cotacao/{idItem}
   fonte = 'S' · nome = DESCRIÇÃO (TR) [150] · precoUnitario = PREÇO WEB
   referencia = LINK da loja [500] · dataCotacao = DATA WEB · marca = LOJA
5. composição: mantém o máximo; descompõe pelos extremos (o mais alto e o mais
   baixo, alternando) até a mediana chegar perto do alvo
   PUT /v1/itens-cotacao-fonte/{idFonte}  <- booleano puro (false = fora da composição)
   piso: 3 fontes; desce a 2 se for o único jeito de chegar ao alvo, e avisa
6. PUT /v1/itens-cotacao/{idItem}/metodo/MEDIANA
   PUT /v1/itens-cotacao/recalculo/{idItem}

VOLTA — cotação para o MCP
7. GET /v1/itens-cotacao/cotacao/{id}                 mediana oficial por item
   GET /v1/itens-cotacao/cotacao/{id}/valorTotal
   GET /v1/cotacoes/{id}/relatorio/pdf                -> salvo ao lado do MCP
   mcp_processo.sincronizar_pesquisa()                CATMAT, MEDIANA, Δ% e STATUS
```

Concluir a cotação (`PUT .../concluir`) **não** é do script: é ato do usuário, na tela,
depois de revisar. O script para no rascunho pronto.

## A composição

Regra do usuário: mantém o máximo de fontes; se precisar aproximar a mediana do preço-alvo,
descompõe **pelos extremos**, podendo ficar com 2-3 preços.

Como o toggle é reversível e não pede justificativa, o script pode compor livremente — e
**recompor** se errar. Piso de 3 fontes por padrão, descendo a 2 quando for o único caminho
até o alvo, com aviso no relatório. Abaixo de 2 não desce.

O relatório por item mostra: fontes encontradas, quais ficaram na composição, mediana antes
e depois, Δ% em relação ao alvo. É o que o usuário revisa antes de concluir a cotação.

## Falhas e como o script se comporta

| situação | comportamento |
|---|---|
| token vence no meio | grava o razão, diz em que item parou, orienta `--capturar` + `--continuar`, sai 1 |
| nenhum candidato de CATMAT dá preço na faixa | STATUS PENDENTE no MCP; segue para o próximo item |
| não chega ao alvo nem com 2 fontes | deixa a composição cheia e marca o item para revisão |
| MCP alterado depois do início | para e aponta a diferença |
| HTTP 4xx/5xx numa escrita | registra, não repete cegamente; itens já feitos não são refeitos |

## Entregáveis

- `pesquisa_compras.py` — o ciclo, com CLI (`--criar`, `--continuar`, `--status`, `--relatorio`)
- `mcp_processo.sincronizar_pesquisa(caminho, resultados)` — CATMAT, MEDIANA, Δ% e STATUS de volta
- testes: razão/reentrância, composição pelos extremos com piso, token vencido no meio,
  MCP alterado, corpos conferidos contra o contrato local

## Confirmado, não mais pendente

- `fonte`: C=Compras.gov.br(I, automática) · F=Fornecedores(IV) · O=Sist. Oficiais exceto
  Compras.gov.br(I) · B=Banco de Preços em Saúde(I) · A=Contratações Similares(II) ·
  M=Mídias Especializadas(III) · T=Tabelas de Referência(III) · S=Sítios Eletrônicos(III)
- `motivoExclusaoCotacao`: 1 Valor Inexequível · 2 Valor inconsistente · 3 Valor
  excessivamente elevado · 4 Local de entrega não compatível · 5 Prazo de entrega não
  compatível · 6 Item diferente do edital · 7 Outros (só para `DELETE`, que este fluxo não usa)

## Resta confirmar em execução

- Se `PUT /v1/itens-cotacao/{id}/{catmat}/{tipo}` zera as fontes já buscadas do item.
