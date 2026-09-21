# APIs do governo federal para licitações (Lei 14.133/2021)

Endpoints verificados ao vivo (2026-06; modulo-pesquisa-preco reverificado em 2026-09-17). Datas PNCP em `AAAAMMDD`; Portal da Transparência em `DD/MM/AAAA`.
Paginação Dados Abertos: `tamanhoPagina` entre **10 e 500** (fora disso = erro); chamar sem o filtro
obrigatório → `404`.

**Limite de requisições (HTTP 429):** o Dados Abertos devolve
`{ "statusCode": 429, "message": "Rate limit is exceeded. Try again in N seconds." }` em rajadas
(aparece com 1 consulta por item, p.ex. adesões de ARP). `precos_abertos.py` e `arp_abertos.py`
repetem respeitando os N segundos anunciados (`_obter`, 4 tentativas) e, se ainda assim falhar,
registram a falha e marcam `coleta_incompleta()` — o relatório avisa em vez de sair parcial com
cara de completo.

**Contrato dos endpoints:** `https://dadosabertos.compras.gov.br/v3/api-docs` devolve o OpenAPI completo (77 rotas, com os parâmetros obrigatórios de cada uma). Consultar ali antes de supor assinatura — foi assim que apareceram o `tipo`+`codigo` do `1_consultarMaterial` e o `ativo` obrigatório do `1_consultarFornecedor`.

## PNCP — busca textual `/api/search/` (sem documentação oficial)

Verificado ao vivo em 2026-09-18. É o buscador do portal; não há contrato publicado, então
**trate tudo abaixo como observado, não como garantido** — e por isso `buscar_pncp()` cai no scan
de `contratacoes/publicacao` quando ele falha.

| Parâmetro | Observado |
|---|---|
| `q` | texto livre — **obrigatório** |
| `tipos_documento` | `edital` \| `ata` \| `contrato` — **obrigatório** (sem ele: HTTP 400 "O filtro tipos_documento é obrigatório"). `ata_registro_preco` devolve 0 |
| `ufs`, `modalidades`, `status` | filtram de verdade (`ufs` em MAIÚSCULAS; `rj` devolve 0). `status=encerradas` reduz o total |
| `pagina`, `tam_pagina` | funcionam; `tam_pagina=500` retorna 500 |
| `tem_resultado` | **aceito e IGNORADO** — o total não muda. Filtrar no cliente pelo campo `tem_resultado` de cada item |
| qualquer outro nome | **ignorado em silêncio**: `xpto=1` devolve o total cheio, como se fosse busca sem filtro |

Resposta: `{"total": n, "items": [...]}`; cada item traz `numero_controle_pncp`, `orgao_cnpj`,
`ano`, `numero_sequencial`, `uf`, `modalidade_licitacao_nome`, `tem_resultado`, `item_url`.
A conexão **cai com frequência** ("Remote end closed connection without response") sem padrão —
repetir resolve.

Do hit ao preço: `/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens` →
`/itens/{n}/resultados` (`valorUnitarioHomologado`, `quantidadeHomologada`, `niFornecedor`).
Cuidado: há contratações em que o `/itens` leva **mais de 90 s** ou devolve 502 — daí o timeout
menor (`TIMEOUT_PNCP`), sem repetição, e o teto de tempo por termo (`LIMITE_BUSCA_S`).

**Fallback:** `/api/consulta/v1/contratacoes/publicacao` (documentado) exige
`codigoModalidadeContratacao` e datas `AAAAMMDD`; o filtro do objeto é por **qualquer** palavra —
exigir todas zera o resultado.

## Regra de CORS — onde cada API pode ser chamada

| Origem da chamada | Pode usar |
|---|---|
| **Navegador** (`file://`, ferramentas HTML em `tools/`) | PNCP (`pncp.gov.br/api/*`, envia `access-control-allow-origin: *`) · BrasilAPI |
| **Somente server-side** (scripts Python) | Dados Abertos (`dadosabertos.compras.gov.br`, **sem** header CORS) · Portal da Transparência (auth por header) |

Por isso as ferramentas de navegador usam PNCP, e os scripts Python usam Dados Abertos (mais rico, por CATMAT, sem token).

---

## 1. PNCP — `https://pncp.gov.br/api` (sem auth, CORS `*`)

Swagger consulta: `/api/consulta/v3/api-docs`.

| Endpoint | Retorna |
|---|---|
| `GET /consulta/v1/contratacoes/publicacao?dataInicial=&dataFinal=&codigoModalidadeContratacao=6&pagina=1` | Contratações por publicação. `codigoModalidadeContratacao` **obrigatório** (6=Pregão, 8=Dispensa). |
| `GET /consulta/v1/atas?dataInicial=&dataFinal=&pagina=1` | Atas de registro de preços. |
| `GET /consulta/v1/contratos?dataInicial=&dataFinal=&pagina=1` | Contratos. |
| `GET /consulta/v1/pca/?anoPca=2024&codigoClassificacaoSuperior=1&pagina=1` | PCA (plano anual) com `itens[]`. |
| `GET /pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens` | Itens de uma compra. |
| `GET /pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens/{n}/resultados` | Resultado homologado do item (`valorUnitarioHomologado`). |
| `GET /search/?q=notebook&tipos_documento=edital&ordenacao=-data&pagina=1&tam_pagina=10` | Busca textual full-text (`tipos_documento` obrigatório: edital\|ata\|contrato). CORS `*`. |

## 2. Compras.gov.br Dados Abertos — `https://dadosabertos.compras.gov.br` (sem auth, **server-side**)

Swagger: `/v3/api-docs` (77 endpoints). Muitos têm gêmeo `_CSV`.

| Módulo / endpoint | Uso |
|---|---|
| `modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoItemCatalogo&codigo={catmat}` | **Preço homologado por CATMAT** (sem token). ⚠ Mudou em 2026-09: `tipo` (`codigoItemCatalogo`\|`codigoPdm`) + `codigo` são obrigatórios; o antigo `codigoItemCatalogo` devolve **404 "Resource not found"**. Filtros: `estado`, `codigoUasg`, `dataCompraInicio/Fim` (ISO), `codigoClasse`, `esfera`. → `scripts/precos_abertos.py` |
| `modulo-pesquisa-preco/3_consultarServico?codigoItemCatalogo={catser}` | Idem para serviços (CATSER) — este **não** mudou: segue com `codigoItemCatalogo`. |
| `modulo-material/4_consultarItemMaterial?codigoClasse=` / `3_consultarPdmMaterial` | Catálogo CATMAT (grupo→classe→PDM→item). `descricaoItem` **não** é busca textual; use classe/PDM. |
| `modulo-servico/6_consultarItemServico` | Catálogo CATSER. |
| `modulo-arp/2_consultarARPItem?codigoUnidadeGerenciadora=&dataVigenciaInicialMin=&dataVigenciaInicialMax=` | Itens de ARP: valor, fornecedor, qtd homologada. (empenho vem zerado aqui) |
| `modulo-arp/4_consultarEmpenhosSaldoItem?numeroAta=&unidadeGerenciadora=` | **Empenho/saldo REAL por item.** Juntar com o 2 por (ata, item). → `scripts/arp_abertos.py` |
| `modulo-contratacoes/2_consultarItensContratacoes_PNCP_14133?codItemCatalogo=&temResultado=true&materialOuServico=M&dataInclusaoPncpInicial=&dataInclusaoPncpFinal=` | **Preço homologado por CATMAT em contratações 14.133** (verificado 2026-09-18). O item já traz `valorUnitarioResultado`, `nomeFornecedor`, `codFornecedor`, `unidadeMedida` e `dataResultado` — não é preciso chamar o endpoint 3 por item. Janela máxima de **365 dias** e `tamanhoPagina` 10..500, senão HTTP 400. → `precos_abertos.coletar_contratacoes()` |
| `modulo-contratacoes/3.1_consultarResultadoItensContratacoes_PNCP_14133_Id?tipo=idCompra&codigo=&idCompraItem=` | Detalhe do resultado (porte do fornecedor, natureza jurídica, classificação SRP). Útil para SICAF/PRECO-03. |
| `modulo-contratacoes/1_consultarContratacoes_PNCP_14133` | Contratações 14.133 (`codigoModalidade` e datas de publicação obrigatórios). |
| `modulo-contratos/1_consultarContratos` (+ itens 2) | Contratos. |
| `modulo-fornecedor/1_consultarFornecedor?ativo=true&cnpj=` (ou `cpf=`) | SICAF básico (verificado 2026-09-18): `ativo`, `habilitadoLicitar`, `porteEmpresaNome`, `naturezaJuridicaNome`, CNAE, município/UF, razão social. **`ativo` é obrigatório** — sem ele o endpoint devolve `404 Resource not found`; `ativo=false` volta vazio (o cadastro some da consulta em vez de aparecer inativo), então *não encontrado = sem cadastro ativo*. → `precos_abertos.consultar_fornecedor()` / `--sicaf` |
| `modulo-uasg/1_consultarUasg` · `modulo-pgc/*` · `modulo-legado/*` (pregões pré-PNCP) · `modulo-ocds/1_releases` | UASG / plano de gestão / legado / Open Contracting. |

## 3. Portal da Transparência — `https://api.portaldatransparencia.gov.br` (TOKEN grátis, **server-side**)

Header `chave-api-dados`. Cadastro: portaldatransparencia.gov.br/api-de-dados/cadastrar-email (gov.br Prata/Ouro).
Respostas em **ISO-8859-1**. Rate: 400–700 req/min conforme horário; estouro suspende 8h.

| Endpoint | Uso |
|---|---|
| `/api-de-dados/licitacoes?codigoOrgao=&pagina=` | Licitações (+ `/itens-licitados`, `/empenhos`). |
| `/api-de-dados/contratos?codigoOrgao=` · `/contratos/cpf-cnpj?cpfCnpj=` | Contratos por órgão / fornecedor. |
| `/api-de-dados/despesas/documentos?dataEmissao=&fase=` | Empenho/liquidação/pagamento (fase 1/2/3). |
| CEIS/CNEP | Sanções a fornecedores (combinar com SICAF do item 2). |

## 4. Apoio — BrasilAPI `https://brasilapi.com.br` (sem auth, CORS `*`)

| Endpoint | Uso |
|---|---|
| `/api/cnpj/v1/{cnpj}` | Razão social, CNAE, situação, sócios — validar fornecedor. |
| `/api/ncm/v1?search={termo}` | Busca NCM por descrição/código. |

---

## Cobertura por etapa do processo

| Etapa | Fonte |
|---|---|
| CATMAT/CATSER (catálogo) | Dados Abertos `modulo-material` / `modulo-servico` |
| Pesquisa de preços (referência TR) | Dados Abertos `modulo-pesquisa-preco` → `precos_abertos.py` (**sem token**) |
| Localizar editais/atas por texto | PNCP `/search` (navegador) |
| Execução de ARP (saldo/empenho) | Dados Abertos `modulo-arp` 2+4 → `arp_abertos.py` (**sem cookie**) |
| Validar fornecedor / sanções | Dados Abertos `modulo-fornecedor` + Transparência CEIS/CNEP |

Fluxo de licitações tem cobertura **100% sem autenticação** entre PNCP + Dados Abertos. Token só p/ Portal da Transparência.

---

## Campos retornados por `modulo-pesquisa-preco/1_consultarMaterial` (2026-09-17)

Úteis para a trilha de auditoria (IN 65/2021): `precoUnitario`, `quantidade`, `dataCompra`,
`dataResultado`, `forma` (SISPP/SISRP), `modalidade`, `criterioJulgamento`, `idCompra`,
`numeroItemCompra`, `codigoUasg`, `nomeUasg`, `nomeOrgao`, `estado`, `municipio`, `esfera`,
`poder`, `niFornecedor`, `nomeFornecedor`, `marca`, `codigoItemCatalogo`, `descricaoItem`,
`siglaUnidadeFornecimento`, `codigoClasse`, `nomeClasse`, `codigoPdm`, `nomePdm`.

---

## 5. Pesquisa de Preços do Compras.gov (SERPRO) — `https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend`

**Não é API pública**, mas **publica o próprio contrato**: `GET /v3/api-docs`
responde 200 com o OpenAPI completo (42 rotas, 69 schemas) — cópia em
`docs/serpro_pesqpreco_openapi.json` (levantado em 2026-09-18, título
"OpenAPI definition v0"). Diferença prática em relação às APIs anteriores:
aqui o script **escreve** no sistema do governo, com a sessão do próprio
usuário.

### Autenticação

| item | valor |
|---|---|
| token | JWT em `localStorage.accessToken` (≈1150 chars) |
| renovação | `localStorage.refreshToken` — não há rota de refresh no contrato |
| validade | **600 s** (10 min), campo `exp` |
| claims | `sub` (CPF), `tipo`, `numero_uasg`, `id_sessao`, `mnemonicos`, `autenticacao`, `iat`, `exp` |
| cabeçalhos | `Authorization: Bearer <token>` + `Origin`/`Referer` do pesqpreco |
| quem sou eu | `GET /v1/info` → CPF, idSessao, numeroUasg |

O token só nasce do login gov.br no navegador. `compras_sessao.py --capturar`
sobe um ouvinte de uso único em `127.0.0.1` (nonce no caminho) e imprime uma
linha de JS para colar no console do navegador logado; o token vai de lá
direto para `~/.config/dev_licita/compras_sessao.json` (modo 600), fora do
repo e fora do histórico do terminal. A página é `https` e o destino é
`http://127.0.0.1`: permitido (localhost é origem confiável), mas o Chrome
manda preflight de *Private Network Access* — por isso o ouvinte responde
`Access-Control-Allow-Private-Network: true` no `OPTIONS`.

**As 42 rotas não trazem refresh.** Sem isso, a janela de trabalho é de 10 min
por captura: o pipeline precisa ser reentrante (guardar `idItemCotacao` de
cada linha do MCP e poder retomar do ponto em que parou), não uma corrida
contra o relógio.

### O fluxo, como o sistema realmente funciona

```
POST   /v1/cotacoes                                       (sem corpo) -> cria a cotação
PUT    /v1/cotacoes/{id}/informacoes-basicas              {titulo<=100, observacao<=500}
POST   /v1/itens-cotacao/cotacao/{id}                     [NovoItemCotacaoCommand, ...]  <- ARRAY, resposta SEM ids
GET    /v1/itens-cotacao/cotacao/{id}                     página Spring -> é daqui que saem os idItemCotacao
PUT    /v1/itens-cotacao/{idItem}/{codigoItemCatalogo}/{tipoItem}    troca o CATMAT do item
PUT    /v1/itens-cotacao/{idItem}                         unidade de fornecimento / quantidade
POST   /v1/itens-cotacao-fonte-compra/item-cotacao/{idItem}   FiltroPesquisaComprasDTO -> busca as compras
POST   /v1/itens-cotacao-fonte-manual/item-cotacao/{idItem}   NovaCotacaoManualCommand -> preço de internet
GET    /v1/itens-cotacao-fonte/item-cotacao/{idItem}      fontes do item (a composição)
DELETE /v1/itens-cotacao-fonte/{idFonte}                  ExcluirItemCotacaoFonteCommand (exclusão lógica)
PUT    /v1/itens-cotacao/{idItem}/metodo/{MENOR|MEDIA|MEDIANA}
PUT    /v1/itens-cotacao/recalculo/{idItem}
GET    /v1/itens-cotacao/cotacao/{id}/valorTotal
PUT    /v1/cotacoes/{id}/concluir      /  PUT .../retornar-para-rascunho
GET    /v1/cotacoes/{id}/relatorio/pdf /  .../csv
DELETE /v1/itens-cotacao/{idItem}      /  DELETE /v1/cotacoes/{id}
```

### Corpos que importam

`NovoItemCotacaoCommand` (o POST recebe uma **lista** deles — o MCP inteiro
numa chamada só):

```
codigo (CATMAT/CATSER) · descricao<=1000 · tipo enum M|S · quantidade
siglaUnidadeFornecimento<=7 · nomeUnidadeFornecimento<=20
capacidadeUnidadeMedida · siglaUnidadeMedida<=7 · nomeUnidadeMedida<=20
```

**O POST dos itens não devolve id nenhum.** A resposta 200 é
`PesquisaComprasRepresentation`, e a única propriedade dela é
`mensagemPesquisaCompras` (string). Não há array, não há `idItemCotacao`, não
há ordem — nada que ligue o que foi enviado ao que foi criado. Quem precisa do
id de cada item (e a etapa 3 inteira precisa: CATMAT, fontes, composição e
mediana são todos por `idItem`) **relê a cotação** e reconcilia:

```
GET /v1/itens-cotacao/cotacao/{id}?page=&size=   -> PageItemCotacaoListaRepresentation
  content[]: ItemCotacaoListaRepresentation
    idItemCotacao · idCotacao · codigo · descricao · quantidade · tipo
    unidadeFornecimentoComposta · media · mediana · fontesCotacao[] · atualizado
    dataHoraAtualizacao
  totalElements · totalPages · number · size · first · last · numberOfElements
```

A reconciliação usada por `pesquisa_compras.lancar_itens` casa pela tripla
(`descricao`, `codigo`, `quantidade`) — os mesmos campos enviados —, agrupando
as chaves repetidas, porque duas linhas do MCP podem ser idênticas. Contagem
diferente em qualquer grupo é erro, não palpite: casar errado põe a mediana de
um item na linha de outro no MCP aprovado. Como a resposta é paginada, a
leitura segue `totalElements`/`totalPages` até o fim — parar na página 0 faria
os itens das outras páginas parecerem não ter entrado, e o ciclo os reenviaria.
E como a cotação pode não estar vazia quando o ciclo começa (o usuário as monta
à mão), a leitura é feita também ANTES do POST: item que já estava lá não é
deste ciclo e não pode ser reclamado.

`NovaCotacaoManualCommand` — é por aqui que o **preço de internet do MCP**
entra como fonte (IN 65/2021 art. 5º, **III** — sítios eletrônicos
especializados; o IV é a pesquisa direta com fornecedores, e a tabela
letra→inciso mais abaixo, lida do próprio frontend, põe `S` no III):

```
*nome<=150 · marca<=80 · *quantidade · *precoUnitario · *dataCotacao
*referencia<=500  <- cabe o link da loja
informacoesAdicionais<=500 · niFornecedor<=36 · dataValidadeCotacao · contato<=80
*fonte enum B|C|A|F|M|O|S|T
```

**A resposta do POST da fonte manual traz o id noutra chave.** É
`ItemCotacaoFonteManualPersistidoRepresentation`, cuja única propriedade é
`idItemCotacaoFonteCriado` — e não `idItemCotacaoFonte`, o nome que as
*leituras* (`ItemCotacaoFonteRepresentation`) usam para o mesmo número. Lendo a
chave das leituras, o id volta nulo e a fonte recém-criada fica sem endereço
para o `PUT` do "Compor". E a resposta **não diz se ela já compõe a
consolidação**: `pesquisa_compras._lancar_fonte_manual` devolve a fonte com
`compoe=None` justamente para que a composição afirme esse estado com uma
chamada, em vez de supô-lo — o preço do MCP entrando ou não na mediana é a
diferença entre o razão e a cotação contarem a mesma história.

`PUT /v1/itens-cotacao/{idItem}/metodo/{MEDIANA}` e
`PUT /v1/itens-cotacao/recalculo/{idItem}` **não declaram `requestBody`**: vão
sem corpo. É o contrário da troca de CATMAT, que exige corpo (`required: true`)
e recebe o array vazio de `BuscaItemCatalogoUnidadeCommand`.

**O PUT do método devolve a mediana oficial.** A resposta 200 de
`.../metodo/{metodoSelecionado}` é `ItemCotacaoRepresentation`:

```
idItemCotacao · idCotacao · codigo · descricao · quantidade · tipo
unidadeFornecimento · unidadeFornecimentoComposta · dataHoraAtualizacao
media · mediana · menorPreco · maiorPreco · desvioPadrao · coeficienteVariacao
metodoSelecionado enum MENOR|MEDIA|MEDIANA · mensagemPesquisaCompras
```

O mesmo schema sai do `GET /v1/itens-cotacao/{idItemCotacao}`, e
`ItemCotacaoListaRepresentation` (a leitura de volta paginada) também traz
`media` e `mediana`. Ou seja: **a mediana nunca precisou ser calculada pelo
cliente**, e era o único número do ciclo afirmado em vez de lido — justamente o
que vira preço de referência no ETP e no TR. As duas divergem por três caminhos
conhecidos: seleção par (o `statistics.median` do Python faz a média das duas
observações centrais; um `median()` de Java pode tomar a menor), as flags que o
cliente não lê (`indiceAplicado`, `compraAtualizada`, `compraMaisDeAno`,
`compraAnuladaRevogada`) e arredondamento (4 casas no razão, 2 na célula).

`pesquisa_compras._definir_metodo` guarda as duas: a calculada continua sendo o
critério do corte da composição, a oficial é a que vai para a planilha, e a
divergência acima de um centavo sai na OBS. **Ordem importa**: a resposta do PUT
do método é anterior ao `recalculo`, então quando ela não traz `mediana` ou traz
uma que diverge da calculada, o ciclo confirma com um `GET` do item **depois** do
recálculo. Conferindo, não gasta a chamada. `mediana` igual a zero vale como
"não li": é item sem nada consolidado, e não R$ 0,00 de preço de referência.

`FiltroPesquisaComprasDTO` — a pesquisa de compras homologadas do item:

```
esfera[] · siglaUF · cidades[] · siglaUFLocalEntrega · cidadesLocaisEntrega[]
quantidadeTempo + unidadeTempo enum D|M   (ou dataInicioCompra/dataFimCompra)
formas[] · modalidade[] · criterioJulgamento[] · quantidadeMinima · quantidadeMaxima
```

**O corpo `{}` é aceito, e é ilegal.** O `requestBody` é `required: true` mas
nenhum campo o é, então `POST /v1/itens-cotacao-fonte-compra/item-cotacao/{id}`
com `{}` responde 200 e devolve compras de **qualquer idade e de qualquer UF**.
A IN SEGES/ME 65/2021, **art. 5º, §1º**, manda que os preços da pesquisa sejam
de contratações celebradas no **ano anterior** à data da pesquisa — e o próprio
sistema sabe disso: é para isso que existe a flag `compraMaisDeAno` em
`ItemCotacaoFonteRepresentation`. Ele só não filtra porque ninguém pediu.

`pesquisa_compras` por isso **nunca manda `{}`**: `filtro_da_busca()` monta
`{"quantidadeTempo": 12, "unidadeTempo": "M"}` como padrão, a CLI expõe
`--meses` e `--uf` (→ `siglaUF`), `conferir_filtro` recusa o filtro vazio e
confere os nomes dos campos contra o contrato, e o filtro efetivamente usado vai
para o livro-razão **item a item**, para o relatório e para o `--status`: sob a
IN 65 o filtro é parte do rastro da pesquisa, e uma retomada pode ter usado
outro.

Conferir contra o contrato não é zelo: o backend **ignora em silêncio** o campo
que não conhece. `{"uf": "RJ"}` não é 400 — é uma busca sem restrição nenhuma,
com o usuário convencido de que pesquisou só o seu estado.

A janela é também o **único freio do custo por item**. Quantas fontes a busca
devolve é a única grandeza sem teto do ciclo (cada fonte que sai da composição é
um PUT), e é ela que decide se um MCP de 40 itens cabe em 1 captura de token de
600 s ou em 8.

`ItemCotacaoFonteRepresentation` — cada linha da composição:

```
idItemCotacaoFonte · fonte · nome · quantidade · precoUnitario · data
compoeConsolidacao (bool)  <- entra ou não na mediana
indiceAplicado · compraMaisDeAno · compraAnuladaRevogada · compraAtualizada
```

`ExcluirItemCotacaoFonteCommand` — **tirar um preço da composição exige
motivo**, o que é exatamente o que a auditoria cobra:

```
motivoExclusaoCotacao enum 1..7 · justificativaExclusaoCotacao<=1000
descricaoOutrosExclusaoCotacao<=50
```

`AplicarIndiceCommand` / `ExcluirIndiceCommand` — correção de valores por
índice sobre um conjunto de fontes (`idsItemCotacaoFonteCompra[]`).

### Consequências para o desenho da etapa 3

1. **Testar candidato de CATMAT não precisa criar nem excluir item.**
   `PUT /v1/itens-cotacao/{idItem}/{codigoItemCatalogo}/{tipoItem}` troca o
   código no mesmo item; roda-se a busca de fontes e lê-se a composição. O
   item só fica com o CATMAT que ficou.
2. **Desabilitar preço pelos extremos é um toggle, não uma exclusão.**
   `PUT /v1/itens-cotacao-fonte/{idFonte}` com um booleano puro no corpo é o
   checkbox "Compor": reversível e sem justificativa (ver abaixo).
3. **O preço de internet do MCP vira fonte manual**, com o link da loja em
   `referencia`. MCP e cotação passam a contar a mesma história.
4. `GET /v1/cotacoes` exige **exatamente uma** opção de consulta
   ("Minhas cotações" / "Da minha UASG" / "Compartilhadas"), senão HTTP 400.
5. `GET /v1/cotacoes/{id}` não existe (405) — as informações da cotação vêm
   de `GET /v1/cotacoes/{id}/informacoes-basicas`.
6. **Os ids dos itens vêm da leitura de volta, não do POST** (ver acima). O
   lançamento é, portanto, `GET` (o que já havia) → `POST` (a lista) → `GET`
   (o que passou a haver) → reconciliação. É também o que torna a retomada
   capaz de responder se um envio interrompido entrou ou não, em vez de só se
   recusar a repeti-lo: `pesquisa_compras` grava no livro-razão, antes do POST,
   os números enviados e os ids que a cotação já tinha.
7. **O relatório em PDF exige `detalhado`.**
   `GET /v1/cotacoes/{id}/relatorio/pdf` tem `detalhado` (boolean) como
   parâmetro de consulta **`required: true`** no contrato — a spec da etapa 3 o
   omite. Sem ele a chamada é 400 e o processo fica sem o anexo que comprova a
   pesquisa. `pesquisa_compras.fechar` manda `detalhado=true`, que é o que traz
   as fontes item a item.
8. **O PDF não passa por `Sessao.pedir`.** A resposta é `application/pdf`, e
   `pedir` decodifica como UTF-8 com `replace` antes de tentar JSON: cada byte
   inválido viraria U+FFFD e o arquivo salvo não abriria. Daí
   `Sessao.baixar`, que devolve os bytes crus e só em 2xx — corpo de erro
   gravado como `.pdf` é anexo que parece existir e não abre.
9. **`possuiItemSemMetodo` é o alarme do fecho.**
   `GET /v1/itens-cotacao/cotacao/{id}/valorTotal` devolve
   `ValorTotalRepresentation` (`valorTotalCotacao`, `possuiItemSemMetodo`).
   Item sem método de cálculo **não entra** no valor total — é o caso do item
   que terminou sem CATMAT servível, que o ciclo deixa de propósito para uma
   pessoa. Concluir a pesquisa nesse estado entrega ao processo um valor que
   não cobre a lista inteira, e por isso a CLI o destaca no bloco "A REVISAR".
   Falha de leitura desse GET devolve `sem_metodo=None`, e não `False`: "não
   li" não é "não há".

### Verificado em 2026-09-18 (cotação 1445924, UASG 744030, nº 346/2026, Rascunho)

| chamada | resultado |
|---|---|
| `GET /v3/api-docs` | 200 — contrato completo |
| `GET /v1/info` | 200 — CPF, idSessao, numeroUasg |
| `GET /v1/cotacoes/1445924/informacoes-basicas` | 200 — status `R` (Rascunho) |
| `GET /v1/itens-cotacao/cotacao/1445924` | 200 — página Spring, 0 itens |
| `GET /v1/itens-cotacao/cotacao/1445924/valorTotal` | 200 — `{valorTotalCotacao:0, possuiItemSemMetodo:false}` |
| `GET /v1/tabelas/dataCargaComprasGovBr` | 200 — `17/09/2026` |
| `GET /v1/tabelas/preferencias-usuario` | 200 |
| `GET /v1/uasgs-compras` | 200 |
| `GET /v1/cotacoes` sem filtro | 400 (mensagem explicando o filtro obrigatório) |

Nenhuma escrita foi exercida nessa verificação: a tabela é só de GETs, contra
uma cotação vazia. As formas de resposta das escritas descritas acima
(`PesquisaComprasRepresentation` no POST dos itens, inclusive) vêm do contrato
`/v3/api-docs`, não de chamada observada. **Confirmar na primeira escrita real**
e atualizar esta seção: se o POST dos itens algum dia passar a devolver os ids,
a leitura de volta continua correta, apenas deixa de ser obrigatória.

### Fontes de preço e o inciso da IN 65/2021

Rótulos e mapa letra→inciso lidos do bundle do frontend
(`main.b4e043ad9fa8bd3ceb17.js`, 2026-09-18: lista `fontes` e
`trocarLetraPorInciso()`). **O preço de internet do MCP entra como `S`.**

| cód | fonte | inciso (art. 5º) |
|---|---|---|
| C | Compras.gov.br — compra homologada, inserida pelo próprio sistema | I (inferido) |
| O | Sistemas Oficiais de Governo — exceto Compras.gov.br | I |
| B | Banco de Preços em Saúde | I |
| A | Contratações Similares pela Administração Pública | II |
| M | Mídias Especializadas | III |
| T | Tabelas de Referência | III |
| S | **Sítios Eletrônicos Especializados** | III |
| F | Fornecedores | IV |

`C` não aparece no combo de fonte manual — é o que o sistema insere ao buscar compras. O
rótulo de `O` ("exceto Compras.gov.br") é o que fecha a leitura do inciso.

### Compor não é excluir

São dois atos diferentes, e confundi-los foi o principal engano do primeiro levantamento:

| ato | chamada | corpo | reversível |
|---|---|---|---|
| tirar/pôr preço na composição (checkbox "Compor") | `PUT /v1/itens-cotacao-fonte/{idFonte}` | **booleano puro** (`true`/`false`) | sim, sem justificativa |
| excluir o preço ("Excluir Preço") | `DELETE /v1/itens-cotacao-fonte/{idFonte}` | `ExcluirItemCotacaoFonteCommand` | não, exige motivo |

O ciclo MCP → cotação → MCP usa **só o toggle**. O `DELETE` leva corpo JSON (visto em
`excluirCompra` no bundle) — `urllib` não manda corpo em DELETE por padrão, então isso
precisa ser explícito no cliente.

Motivos de exclusão (só para o `DELETE`): 1 Valor Inexequível · 2 Valor inconsistente ·
3 Valor excessivamente elevado · 4 Local de entrega não compatível · 5 Prazo de entrega
não compatível · 6 Item diferente do edital · 7 Outros. A tela limita a justificativa a
**500** caracteres, embora o contrato aceite 1000.

### Resta confirmar em execução

Nada aqui bloqueia o ciclo — ele foi escrito para funcionar sem as respostas —,
mas **as quatro primeiras saem de uma única cotação real pequena**, e é por isso
que o teste de fumaça com o usuário presente é o próximo passo da etapa 3, antes
de qualquer coisa nova. Anote a resposta aqui quando souber.

1. **`PUT /v1/itens-cotacao/{id}/{catmat}/{tipo}` zera as fontes já buscadas do
   item?** O código não depende da resposta: `buscar_fontes_do_item` julga o
   candidato só pelas fontes *novas* e tira da composição o que sobrou do
   candidato recusado. Mas a resposta é barata: aplique o CATMAT A, busque,
   anote os `idItemCotacaoFonte`; troque para o CATMAT B e faça o `GET` das
   fontes **sem buscar de novo**. Se a lista voltar vazia, zera; se voltar com
   os mesmos ids, não zera (e o `_tirar_da_composicao` é o que impede o preço de
   outro artigo de entrar na mediana).
   Se zerar, os ids que `buscar_fontes_do_item` leu antes da busca do candidato
   aceito já não existem, e o `PUT` do "Compor" sobre eles responde **404**.
   `_tirar_da_composicao` trata esse 404 como "essa fonte não está mais lá" e
   segue — como `_trocar_catmat` já fazia com o mesmo status. Erguê-lo como erro
   deixava o item em laço permanente: a etapa não avançava, o `--continuar`
   retestava os mesmos candidatos na mesma ordem e tomava o mesmo 404, queimando
   uma captura de token por tentativa. 401, 400 e 5xx continuam parando o ciclo.
2. **O backend devolve `descricao`, `codigo` e `quantidade` inalterados na
   leitura de volta?** A reconciliação de `lancar_itens` chaveia exatamente
   nessa tripla. Um backend que normalize a descrição (maiúsculas, espaços,
   acentos) ou que atribua um `codigo` a item enviado sem CATMAT faz o ciclo
   **recusar** — com segurança, sem duplicar nada, mas travando o lançamento e
   pedindo intervenção na tela. Confira comparando o corpo enviado com o
   `content` do `GET /v1/itens-cotacao/cotacao/{id}`, campo a campo.
3. **O `PUT` de CATMAT aceita o corpo `[]`?** Três fontes discordam dessa rota:
   o OpenAPI (`docs/serpro_pesqpreco_openapi.json`) a descreve como consulta ao
   catálogo, com `requestBody` `required: true` de
   `BuscaItemCatalogoUnidadeCommand`; este documento a registra, por observação
   do frontend ao vivo, como a troca de CATMAT do item; e dois scripts antigos
   do repo a usam dos dois jeitos — `srp_main.py` chama sem corpo e só registra
   aviso quando ela reclama, `fase1_carpintaria_precos.py` manda o próprio item
   relido. `pesquisa_compras._trocar_catmat` manda `[]`, que satisfaz o
   `required: true` sem restringir unidade nenhuma, e **para o ciclo** se a
   recusa não for 404 — de propósito, para a divergência aparecer.
4. **Com que estado de "Compor" nasce a fonte manual?** O ciclo não depende
   disso: devolve a fonte com `compoe=None` e *afirma* o estado com um `PUT`.
   Saber a resposta poupa uma chamada por item dentro da janela de 600 s.

E uma quinta, que não sai do mesmo teste:

- Se um `POST` de fonte manual que responde 5xx pode ter gravado a fonte assim
  mesmo. Nesse caso a retomada relê as fontes do item e o preço duplicado entra
  na composição: aparece no rascunho que o usuário revisa, mas puxa a mediana.
  Hoje não há recuperação para isso, só a revisão na tela.

---

## Observado na primeira execução real (2026-09-21, cotação 1446911, UASG 744030)

Três das cinco perguntas em aberto foram respondidas contra o sistema de
verdade, e duas coisas novas apareceram. **O que está aqui foi visto, não
inferido do contrato.**

### `POST /v1/cotacoes` devolve a cotação inteira

Sem corpo na requisição. 200 com `{idCotacao, uasg, ano, numero, status:{codigo,
descricao}, idCotacaoOrigem, numeroCotacaoOrigem, anoCotacaoOrigem, uasgOrigem,
editor, titulo, observacao}`. `status.codigo` nasce `"R"` (Rascunho) e `titulo`/
`observacao` nascem `null` — daí o `PUT .../informacoes-basicas` logo em seguida.

### `POST /v1/itens-cotacao/cotacao/{id}` confirma: nenhum id na resposta

200 com `{"mensagemPesquisaCompras": ""}`. A leitura de volta é o único jeito de
saber o `idItemCotacao` de cada linha — não é precaução, é a única via.

### A leitura de volta devolve o texto **byte a byte** (pergunta 2, respondida)

Mandado e recebido, sem uma diferença:

```
enviado:  "TESTE FUMACA A — item sem CATMAT, com acentuação e  espaços  duplos"
recebido: "TESTE FUMACA A — item sem CATMAT, com acentuação e  espaços  duplos"
```

Acento, travessão e espaço duplo preservados. `codigo: null` continua `null` (o
backend **não** atribui CATMAT a item que foi sem ele); `codigo: 150413` volta
como inteiro; `quantidade` volta inteira. **A reconciliação pela tripla
(descrição, código, quantidade) é segura.**

Um detalhe que não afeta a tripla: `unidadeFornecimentoComposta` volta montada a
partir do `nomeUnidadeFornecimento`, com espaço à direita — mandando
`siglaUnidadeFornecimento: "CX"` e `nomeUnidadeFornecimento: "CAIXA"`, volta
`"CAIXA "`. Não use esse campo para casar item.

### `PUT /v1/itens-cotacao/{id}/{catmat}/{tipo}` exige corpo (pergunta 3, respondida)

| corpo | resposta |
|---|---|
| `[]` | **200**, corpo `[]` |
| nenhum | **400** Bad Request |

Resolve a divergência entre as três fontes: a rota **é** a troca de CATMAT (o
código muda e a leitura de volta confirma), e o `requestBody` obrigatório do
contrato é real. Mandar sem corpo, como o plano previa, reprovaria todo
candidato de todo item — e, com o `continue` que o plano também previa, a
planilha inteira voltaria com CATMAT vazio, sem um erro sequer.

### A busca de compras recusa filtro vazio e janela maior que um ano

| filtro | resposta |
|---|---|
| `{}` | **400** `{"mensagem": "Um período precisa ser especificado para a execução da pesquisa"}` |
| `{"quantidadeTempo": 60, "unidadeTempo": "M"}` | **400** `{"mensagem": "A pesquisa deve ser aplicada nas compras concluídas até 12 meses / 365 dias."}` |
| `{"quantidadeTempo": 12, "unidadeTempo": "M"}` | **200** `{"mensagemPesquisaCompras": null}` |

Duas consequências:

1. O filtro vazio que o código mandava antes de `b7f388a` **não era só um
   problema de conformidade — era um 400 em todo item.** A etapa 3 não teria
   funcionado uma vez sequer.
2. Os 12 meses da IN 65/2021 art. 5º §1º são **teto imposto pelo backend**, não
   só regra jurídica. `JANELA_MAXIMA_MESES` recusa localmente para não gastar
   chamada da janela de 600 s ouvindo o servidor dizer o mesmo.

`GET /v1/itens-cotacao-fonte-compra/item-cotacao/{id}/ultimo-filtro` devolve o
filtro com a forma **de leitura**, diferente da de escrita: `unidadeTempo` volta
como objeto `{"codigo": "M", "descricao": "Meses"}`, não como a string `"M"`.
Quem reaproveitar esse retorno como corpo de uma nova busca precisa converter.

### Resta confirmar — RESPONDIDAS em 2026-09-21, ver a seção seguinte

As três perguntas abaixo precisam de um item que a busca **encontre**: no teste,
o CATMAT 150413 não trouxe nenhuma compra na janela de 12 meses, e sem fonte
nenhuma as três ficam sem resposta.

1. Trocar o CATMAT (ou repetir a busca) apaga as fontes já encontradas? Com
   fontes na mão: anotar os `idItemCotacaoFonte`, trocar o código e reler **sem**
   buscar de novo. Lista vazia ⇒ apaga; mesmos ids ⇒ não apaga. O código está
   escrito para funcionar dos dois jeitos, e `_tirar_da_composicao` já tolera o
   404 que o caso "apaga" produz.
2. Qual o estado padrão de "Compor" da fonte manual recém-lançada? O ciclo
   afirma o estado com um PUT em vez de supor, ao custo de uma chamada por item.
3. A `mediana` que o `PUT .../metodo/MEDIANA` devolve já é a de depois do
   recálculo? Comparar com um `GET /v1/itens-cotacao/{id}` feito após o
   `PUT .../recalculo/{id}` no mesmo item.

### O ciclo completo rodou (2026-09-21, cotação 1447174, 3 itens)

MCP de teste com preços de loja reais. **As cinco perguntas em aberto estão
respondidas**, e três coisas novas apareceram.

| item | CATMAT | alvo | mediana | Δ% | desfecho |
|---|---|---|---|---|---|
| 1 fita isolante | — | 54,33 | — | — | PENDENTE: 4 candidatos testados, nenhum trouxe preço na faixa |
| 2 parafuso M6x40 inox | 406114 | 18,46 | **17,45** | −5,5 % | COTADO |
| 3 lâmpada LED 9 W | 348843 | 5,07 | 14,60 | **+188 %** | COTADO, sinalizado A REVISAR |

O item 2 é o caso completo e vale destrinchar. A busca trouxe 6 compras
homologadas (`fonte.codigo` **"C"**), o preço de loja entrou como fonte manual
(`"S"`), a composição cortou **só o extremo alto** (22,78) e a mediana de
[8,10 · 8,80 · **14,20** · 20,70 · 21,11 · 21,11] deu 17,45 — o mesmo número
que o `PUT .../metodo/MEDIANA` devolveu e o mesmo que foi para a planilha.

O item 3 é o outro caso que importa: o CATMAT casou com uma lâmpada melhor que
a pedida, a mediana saiu a 188 % do alvo, e o script **não engoliu** — gravou e
pôs no bloco A REVISAR. É para isso que o `delta_pct` existe.

### Pergunta 1 — trocar o CATMAT **não** apaga as fontes

Experimento direto no item 2, que tinha 9 fontes: `PUT .../{outro}/M` → 200, e
`GET` logo depois, **sem nova busca**, devolveu as mesmas 9. Portanto testar
candidato em sequência acumula, e o mecanismo de `vistas` de
`buscar_fontes_do_item` — contar só as fontes que ainda não tinham sido vistas,
e desligar da composição as do candidato recusado — **não é precaução: é o que
impede a mediana de se formar com preços de outro artigo**.

### Pergunta 5 — a mediana oficial bate com a calculada

17,45 nos dois lados, numa composição de **6 fontes** (contagem par). Era o
caso que preocupava: `statistics.median` faz a média das duas centrais, e um
`median()` que pegasse a inferior daria 14,20. O backend concorda com o Python.
A conferência continua no código — um acordo observado não é um contrato.

### `dataCotacao` quer ISO **com hora**

| enviado | resposta |
|---|---|
| `21/09/2026` | **400** seco (formato do Spring, sem `mensagem`) |
| `2026-09-21` | **400** seco |
| `2026-09-21T00:00:00` | **200** |
| campo ausente | **200** (é opcional, apesar de `required` no contrato) |

A hora vai zerada: o MCP registra o dia da coleta, não a hora. `_data_iso`
converte de `dd/mm/aaaa` e recusa o que não reconhece nomeando o item.

### Erro de regra de negócio vem com `mensagem`; erro de formato, não

Recusa de regra (`"Um período precisa ser especificado..."`) chega em
`{"mensagem": ...}`. Erro de desserialização chega no formato do Spring
(`timestamp`, `status`, `error`, `path`) e **não diz o que está errado** — foi
preciso reproduzir a chamada variando um campo de cada vez para achar a data.
`_falhou` passou a repetir os dois no erro, porque sem isso cada 400 custa uma
captura de token de 600 s só para descobrir o motivo.

### Confirmado ao vivo

- `POST /v1/itens-cotacao-fonte-manual/...` devolve `{"idItemCotacaoFonteCriado": N}`.
- `PUT /v1/itens-cotacao-fonte/{id}` com corpo **`false`** (booleano puro) → 200: é o "Compor".
- Fontes recém-buscadas nascem com `compoeConsolidacao: true`, `fonte.codigo: "C"`.
- `sugerir_catmat` funciona dentro do ciclo: o item 1 recebeu 4 candidatos e os
  recusou pela faixa do alvo; o item 2 aceitou o primeiro.

### O frontend tem uma rota só com id (lido do bundle, 2026-09-21)

`main.<hash>.js` do `pesquisa-precos-frontend` declara **nove rotas**, e apenas
uma recebe parâmetro:

```
'', 'acesso-nao-autorizado', 'arealogada', 'iniciar-sessao', 'loginfake',
'manter-cotacao-basica/:id', 'pesquisa', 'relatorio', 'sessao-encerrada'
```

`manter-itens`, `manter-consolidacao` e `manter-compras-gov-br` **não são
rotas**: são componentes dentro de `manter-cotacao-basica`, abertos por aba e
modal, com o item guardado em `sessionStorage`. Logo **não existe endereço por
item** — quem quiser levar o usuário a um item específico só pode levá-lo à
cotação. O relatório, o `--status` e o `--painel` linkam a cotação e nomeiam o
item; inventar `.../item/{id}` daria 404 ou, pior, a tela errada.

