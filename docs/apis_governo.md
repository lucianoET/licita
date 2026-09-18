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

**Não é API pública.** É o backend do frontend Angular do "Pesquisa de Preços" do
Compras.gov. Só responde com um JWT de sessão do gov.br. Diferença prática em
relação às APIs acima: aqui o script **escreve** no sistema do governo (cria a
cotação do processo), então tudo é feito com a sessão do próprio usuário.

### Autenticação

| item | valor |
|---|---|
| token | JWT em `localStorage.accessToken` (≈1150 chars) |
| renovação | `localStorage.refreshToken` (≈820 chars) — rota ainda **não confirmada** |
| validade | **600 s** (10 min) — campo `exp` |
| claims | `sub`, `tipo`, `numero_uasg`, `id_sessao`, `mnemonicos`, `autenticacao`, `iat`, `exp` |
| cabeçalhos | `Authorization: Bearer <token>`, `Origin`/`Referer` do pesqpreco |

O token só nasce do login gov.br no navegador. `compras_sessao.py --capturar`
sobe um ouvinte em `127.0.0.1` e imprime uma linha de JS para colar no console
do navegador logado — o token vai do navegador direto para
`~/.config/dev_licita/compras_sessao.json` (modo 600), sem passar pelo
histórico do terminal nem pelo repositório.

Detalhe de navegador: a página é `https` e o destino é `http://127.0.0.1`.
Isso é permitido (localhost é origem confiável), mas o Chrome manda um
preflight de *Private Network Access* — por isso o ouvinte responde
`Access-Control-Allow-Private-Network: true` no `OPTIONS`.

### Rotas do bundle do frontend (levantadas em 2026-09-18)

Os métodos HTTP não saem do bundle (são montados a partir de variáveis).
Confirmado por enquanto só o `GET` de leitura.

```
v1/cotacoes                                  v1/itens-cotacao-fonte/
v1/cotacoes/                                 v1/itens-cotacao-fonte/item-cotacao/
v1/itens-cotacao/                            v1/itens-cotacao-fonte-compra/
v1/itens-cotacao/cotacao/                    v1/itens-cotacao-fonte-compra/aplicar-indice
v1/itens-cotacao/cotacao/unidade-secundaria/ v1/itens-cotacao-fonte-compra/excluir-indice
v1/itens-cotacao/recalculo/                  v1/itens-cotacao-fonte-compra/item-cotacao/
v1/anexo-manual/                             v1/itens-cotacao-fonte-manual/
v1/fornecedor/                               v1/tabelas/
v1/uasgs-compras
```

Confirmado em 2026-09-18 contra a cotação 1445924:
`GET /v1/itens-cotacao/cotacao/1445924?page=0&size=5` → **HTTP 200**, 0 itens.

### O que falta mapear

1. Se o backend publica o contrato (`/v3/api-docs` e afins) — `--sondar` varre
   os candidatos. Achando, não é preciso adivinhar corpo de requisição nenhum.
2. Corpo do `POST` de criação de item e se o `DELETE` do item é aceito
   (define se dá para testar candidatos de CATMAT dentro da cotação real).
3. Rota de renovação pelo `refreshToken` — `--renovar` testa os candidatos.
   Sem ela, a janela de trabalho é de 10 min por captura.
