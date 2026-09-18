# Pesquisa de preços no Compras.gov a partir do MCP aprovado (etapa 3)

Data: 2026-09-18 · Status: desenho aprovado, pendente de plano de implementação

## Objetivo

Com o MCP aprovado (etapas 1 e 2), **criar e preencher a pesquisa de preços no Compras.gov**:
cotação, itens, CATMAT, fontes (compras homologadas + o preço de internet do MCP como fonte
manual), composição da mediana e método. Ao fim, **devolver CATMAT e mediana para o MCP**, que
passa a ser o espelho fiel da pesquisa oficial — é desse par que as etapas seguintes (DFD/ETP/TR)
tiram o valor de referência.

O que **não** muda: a descrição é a do usuário (coluna DESCRIÇÃO (TR) do MCP). O CATMAT da
pesquisa nunca reescreve a descrição.

## Contexto — o que o contrato do SERPRO permite

Levantado em 2026-09-18 de `GET /v3/api-docs` (cópia em `docs/serpro_pesqpreco_openapi.json`,
resumo em `docs/apis_governo.md` §5). Três fatos decidiram o desenho:

1. **Trocar o CATMAT de um item existente é uma chamada**
   (`PUT /v1/itens-cotacao/{idItem}/{catmat}/{tipo}`). Testar candidato não exige criar nem
   excluir item — a cotação não acumula lixo.
2. **Tirar preço da composição exige motivo** (`ExcluirItemCotacaoFonteCommand`: enum 1..7 +
   justificativa até 1000 chars). A composição já nasce auditável; o script tem que **escrever
   justificativa que se sustente**, não preencher campo.
3. **Não há rota de renovação de token.** Janela de 10 min por captura. Isso não é detalhe de
   implementação: é o que obriga o pipeline a ser **reentrante**.

## Abordagem

Script `pesquisa_compras.py` que lê o MCP aprovado, executa o fluxo contra o backend e grava o
progresso num **livro-razão** ao lado da planilha. Qualquer interrupção (token vencido, rede,
Ctrl-C) é retomada de onde parou, sem refazer nem duplicar o que já entrou no sistema do governo.

Descartado: guardar o `idItemCotacao` numa coluna do MCP. A planilha é o instrumento de trabalho
do usuário, aberta e editada durante o processo; misturar identificador de sistema com conteúdo
revisável convida a inconsistência e mexe num esquema de 19 colunas já testado.

### Livro-razão `<mcp>.cotacao.json`

```
assinatura_mcp   assinatura_itens() do MCP no momento em que a cotação começou
id_cotacao       criado uma vez
itens            { "<num do item>": { id_item, catmat, tentativas[], fontes_ok,
                                      fonte_manual_id, composicao[], metodo, mediana } }
etapa            última etapa concluída, por item
```

Se a assinatura do MCP mudar depois do início, o script **para** e diz o que mudou: continuar
sobre um MCP alterado produziria cotação que não corresponde ao mapa aprovado.

## Fluxo

Nada é escrito no Compras.gov sem `conferir_aprovacao()` do MCP passar.

```
0. sessão      Sessao.do_arquivo(); sem token válido, orienta --capturar e sai 1
1. cotação     POST /v1/cotacoes           -> id_cotacao no razão
               PUT  .../informacoes-basicas  titulo = objeto do MCP, observacao = NUP
2. itens       POST /v1/itens-cotacao/cotacao/{id}  com a LISTA inteira do MCP
               (codigo = CATMAT do MCP se houver; descricao = DESCRIÇÃO (TR);
                tipo = M; quantidade e unidade = as otimizadas)
               -> id_item por linha, no razão
3. por item, com CATMAT candidato:
   3a. PUT /v1/itens-cotacao/{idItem}/{catmat}/M
   3b. POST /v1/itens-cotacao-fonte-compra/item-cotacao/{idItem}  (FiltroPesquisaComprasDTO)
   3c. GET  /v1/itens-cotacao-fonte/item-cotacao/{idItem}  -> fontes
   3d. avalia: há preço na faixa do alvo? (mesma regra de precos_abertos.compor_mediana:
       faixa [alvo/3, alvo*3]) Se não, próximo candidato; esgotados, item fica PENDENTE
4. fonte manual  POST /v1/itens-cotacao-fonte-manual/item-cotacao/{idItem}
                 nome = DESCRIÇÃO (TR) truncada em 150; precoUnitario = PREÇO WEB;
                 referencia = LINK da loja; marca/contato = LOJA; dataCotacao = DATA WEB
5. composição  mantém o máximo; corta pelos extremos (o mais alto e o mais baixo,
               alternando) até a mediana chegar perto do alvo, com piso de 3 fontes;
               cada corte = DELETE /v1/itens-cotacao-fonte/{idFonte} com motivo + justificativa
6. método      PUT /v1/itens-cotacao/{idItem}/metodo/MEDIANA
               PUT /v1/itens-cotacao/recalculo/{idItem}
7. fecho       GET /v1/itens-cotacao/cotacao/{id}/valorTotal
               GET /v1/cotacoes/{id}/relatorio/pdf  -> salva ao lado do MCP
               mcp_processo.sincronizar_pesquisa(): grava CATMAT, MEDIANA, Δ% e STATUS
```

Concluir a cotação (`PUT .../concluir`) **não** é do script: é ato do usuário, na tela, depois de
revisar. O script para no rascunho pronto.

## A composição e sua justificativa

Regra do usuário, já validada: mantém o máximo de fontes; se precisar aproximar a mediana do
preço-alvo, desabilita **pelos extremos**, 2 a 3 preços podendo ficar na combinação.

Implementação: reaproveita a lógica de faixa de `precos_abertos.compor_mediana` (faixa
`[alvo/3, alvo*3]`) para decidir o que é extremo defensável, e corta um de cada vez, recalculando
a mediana, com **piso de 3 fontes** — abaixo disso a pesquisa perde sustentação (IN 65/2021
art. 6º) e o item vai para revisão em vez de continuar cortando.

A justificativa de cada corte é gerada a partir do **fato**, nunca do objetivo: preço fora da
faixa, compra com mais de um ano, compra anulada/revogada, quantidade incompatível (o
`ItemCotacaoFonteRepresentation` entrega `compraMaisDeAno`, `compraAnuladaRevogada`, `quantidade`).
Um corte que não tenha fato que o sustente **não é feito** — o item vai para revisão do usuário.
Isso é o que separa composição de maquiagem de preço, e é a única leitura que sobrevive a uma
auditoria.

## Falhas e como o script se comporta

| situação | comportamento |
|---|---|
| token vence no meio | grava o razão, informa o item onde parou, orienta `--capturar` e `--continuar`, sai 1 |
| item sem preço na faixa em nenhum candidato | STATUS PENDENTE no MCP; segue para o próximo item |
| composição chegaria a menos de 3 fontes | para de cortar, marca o item para revisão |
| MCP alterado depois do início | para e aponta a diferença |
| HTTP 4xx/5xx numa escrita | registra, não repete cegamente; itens já feitos não são refeitos |

## Entregáveis

- `pesquisa_compras.py` — o pipeline, com CLI (`--criar`, `--continuar`, `--status`, `--relatorio`)
- `mcp_processo.sincronizar_pesquisa(caminho, resultados)` — CATMAT, MEDIANA, Δ% e STATUS de volta
- testes: razão/reentrância, composição com justificativa por fato, piso de 3 fontes, token
  vencido no meio, MCP alterado, corpos conferidos contra o contrato local

## Pendências antes do plano

- Legenda de `fonte` (B, C, A, F, M, O, S, T) e de `motivoExclusaoCotacao` (1..7): definem em que
  inciso da IN 65/2021 o preço de internet é lançado e com que motivo o corte é registrado.
  Só existem nas telas.
- Confirmar se `PUT /v1/itens-cotacao/{id}/{catmat}/{tipo}` zera as fontes já buscadas do item.
