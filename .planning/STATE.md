---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
current_phase: 3
current_phase_name: Pesquisa de Preços 2.0 — fontes oficiais + auditoria
status: executing
stopped_at: "Etapa 3 do fluxo do processo concluída (MCP aprovado → cotação no Compras.gov → MCP), implementada em pesquisa_compras.py com compras_sessao.py e mcp_processo.py estendidos. A revisão de ponta a ponta achou e fechou 3 bloqueadores (404 em _tirar_da_composicao travava o item em laço; busca ia com filtro vazio, sem a janela de 12 meses da IN 65 art. 5º §1º; a mediana da planilha era calculada e não lida do Compras.gov). O teste de fumaça foi feito em 2026-09-21 e as 5 perguntas estão respondidas (ver docs/apis_governo.md). Restam: apagar as cotações de teste 1446911/1447174 e o bug do otimizador de embalagem do srp_main. Próximo: etapa 4 (DFD/ETP/TR a partir do MCP aprovado), a de menor urgência para o usuário"
last_updated: "2026-09-21T14:00:00.000Z"
last_activity: 2026-09-21
last_activity_desc: "Teste de fumaça da etapa 3 contra o Compras.gov real: ciclo completo em 3 itens, as 5 perguntas em aberto respondidas, dataCotacao e teto da janela corrigidos; 659 testes"
progress:
  total_phases: 4
  completed_phases: 3
  total_plans: 6
  completed_plans: 6
  percent: 75
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-07-06)

**Core value:** Pesquisa de preços por item, defensável perante auditoria (IN 65/2021), com o mínimo de trabalho manual — a mediana composta com fontes rastreáveis tem que estar certa.
**Current focus:** Phase 3 — Pesquisa de Preços 2.0. As frentes PRECO estão fechadas; o trabalho corrente é o fluxo do processo em 4 etapas, cuja **etapa 3 acabou de ser concluída**.

## Current Position

Phase: 3 — Pesquisa de Preços 2.0 — fontes oficiais + auditoria
Plan: docs/superpowers/plans/2026-09-19-pesquisa-compras-ciclo.md — 11 tasks, concluído
Status: Etapa 3 do fluxo do processo entregue e verde na suíte; aguarda o teste de fumaça com o sistema real, com o usuário presente
Last activity: 2026-09-19 — ciclo MCP → cotação no Compras.gov → MCP (598 testes)

Progress: [████████░░] 75%

Feito nas frentes PRECO: LIB-02, PRECO-05 (modulo-contratacoes), descobridor de CATMAT, PRECO-04 (adesões de ARP, Lei 14.133 art. 86), PRECO-03 (SICAF na auditoria) e PRECO-01 (busca textual no PNCP). PRECO-02 foi descartado (NFe é o inciso V da IN 65 e a API do Transparência não busca por produto).

**Fluxo do processo (vocabulário separado das fases do projeto):**

| etapa | o que é | estado |
|---|---|---|
| 1 | MCP: pedido → planilha de itens | pronta (`mcp_processo.py`) |
| 2 | preço-alvo: preço de loja + overprice, ou mediana do PNCP | pronta (`mcp_processo.py`, `precos_abertos.py`) |
| 3 | MCP aprovado → cotação no Compras.gov → CATMAT e mediana de volta no MCP | **pronta** (`pesquisa_compras.py`) |
| 4 | DFD/ETP/TR a partir do MCP aprovado e da aba PROCESSO | não começada — spec própria a fazer |

A etapa 3 é reentrante pelo livro-razão `<MCP>.cotacao.json`, porque o token do Compras.gov vive 600 s e não tem rota de renovação: parar no meio de uma lista grande é o funcionamento normal, e o `--continuar` retoma. O script **não conclui a cotação** — concluir é ato do usuário, na tela, depois de revisar o relatório por item. A etapa 4 é a que o usuário declarou de **menor urgência** (hoje DFD/ETP/TR são feitos em Word/Excel e transcritos à mão).

## Performance Metrics

**Velocity:**

- Total plans completed: 4
- Average duration: N/A
- Total execution time: 0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 1 | 4 | - | - |

**Recent Trend:**

- Last 5 plans: N/A
- Trend: N/A

*Updated after each plan completion*
| Phase 01 P01 | 15min | 3 tasks | 1 files |
| Phase 01-funda-o-lib-de-fontes-de-pre-o-testes P02 | 12min | 3 tasks | 1 files |
| Phase 01 P03 | 45min | 3 tasks | 3 files |
| Phase 01 P04 | 15min | 3 tasks | 3 files |
| Phase 01.1 | - | 9 achados | 5 files |
| Phase 02 P01 | - | 8 tasks | 12 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Roadmap: Fase "Ferramentas browser + integração final" sugerida na pesquisa foi dobrada dentro da Fase 2 — PRECO-01 já cobre browser+CLI como um único requisito e granularidade coarse pede combinar agressivamente.
- Roadmap: Fase 3 (Documentos) depende só da Fase 1 (lib), não da Fase 2 (fontes novas) — parser de pedido já existe e é independente das fontes de preço novas.
- [Phase ?]: unidecode não instalado no .venv — dependência fantasma (norm() usa unicodedata stdlib)
- [Phase ?]: Remoção de skill global em ~/.claude exige aprovação direta do usuário — classificador bloqueia rm/mv do agente
- [Phase ?]: decode_jwt_exp usa padding base64 -len(raw)%4 (evita padding extra quando payload já alinhado a 4 bytes) — Correção incidental durante a unificação das 2 implementações de JWT decode, sem mudar o contrato de retorno
- [Phase ?]: Guarda de zero-division em simplificar_similares mantida mesmo sendo hoje redundante com o filtro externo com=[...] — Defensiva contra o filtro externo ser alterado no futuro; instruído explicitamente pelo PATTERNS.md/threat model T-02-DOS
- [Phase 1]: Task 3 (mediana SERPRO de srp_por_item.py) aprovada sem teste ao vivo — valor é só log/fallback, a mediana oficial vem do GET /v1/itens-cotacao/{iid} — Análise estática + 3 casos sintéticos; teste ao vivo bloqueado por permissões e token expirado
- [Phase 1]: pa.compor_mediana pode excluir fonte governamental da composição estimada quando distante do alvo (fonte continua habilitada na cotação) — Divergência de filosofia aceita pelo usuário no checkpoint da Task 3
- [Phase 1]: '1.234.56' fixado por caracterização retornando None em _parse_preco_br — LIB-03 pede cobertura, não correção
- [Phase 1]: Colapso de consolidação sem modelo detectável (M6/M8 mesma chave) fixado como GAP CONHECIDO por teste de caracterização — inverter assert quando corrigido
- [Phase 1]: _selftest() mantido em precos_abertos.py como smoke check standalone — migração para pytest é aditiva, não substitutiva

- [2026-09-16]: Fases trocadas — Documentos (DFD/ETP/TR) virou Fase 2; Pesquisa de Preços 2.0 virou Fase 3. Motivo: documentos não dependem das fontes novas e a Pesquisa 2.0 tem bloqueios externos.
- [2026-09-16]: Formatação dos .docx é Arial 12 (instrução do projeto PNCP_Assistant), não Calibri — DOC-04 corrigido.
- [2026-09-16]: WR-01 resolvido habilitando na API só as fontes da composição; se a composição exclui a governamental, ela volta e a mediana é recalculada sobre o conjunto habilitado (substitui a divergência aceita na Fase 1).
- [2026-09-16]: Rascunhos soltos arquivados em `_arquivo/2026-09-16/` (ignorado); `build.sh` só empacota skills com SKILL.md versionado; `~/.claude/skills/analise-arp` virou symlink para o repo.

- [2026-09-17]: ETP segue a IN SEGES/ME 58/2022 art. 9º (ordem do ETP Digital), não a ordem do art. 18 da Lei; obrigatórios I, V, VI, VII, XIII.
- [2026-09-17]: docs_processo.py não redige nem chama IA — Claude escreve o JSON; o script valida e monta. Qualquer ERRO bloqueia toda a saída.
- [2026-09-17]: --planilha prevalece sobre itens do JSON (planilha = fonte atualizada da pesquisa).

- [2026-09-17]: O endpoint 1_consultarMaterial (Dados Abertos) trocou `codigoItemCatalogo` por `tipo`+`codigo` em 2026-09 — toda pesquisa sem token estava voltando 404 silenciosamente. Corrigido e coberto por teste.
- [2026-09-17]: A trilha de auditoria sai na aba FONTES da planilha e em <planilha>_auditoria.json; alerta quando a mesma CATMAT serve a mais de um item.

- [2026-09-17]: Método confirmado pelo usuário — preço-alvo = preço de mercado x overprice; CATMAT é chave de busca e pode ser similar; a especificação real é a do TR; ao encerrar o item da pesquisa, todos os preços ficam nele (habilitados e desabilitados); um item de pesquisa pode servir a variantes de preço próximo (limite adotado: 30%).
- [2026-09-17]: compor_mediana passou a escolher a mediana mais próxima do alvo, sem preferir acima nem abaixo.
- [2026-09-18]: PRECO-04 — adesões por item (modulo-arp/5) com os limites do art. 86 (50% por órgão, 200% no total). Na UASG 744030/2024: 144 itens com carona, R$656.439,79 aderidos, 1 estouro real de 60% (ata 00605/2024 item 00063).
- [2026-09-18]: Estrutura do ETP conferida contra ETP real do ETP Digital (41/2026): entra `area_requisitante` (campo 3), títulos passam a ser os da tela e a numeração dos blocos começa em 2 (campo 1 = Informações Básicas, do sistema).
- [2026-09-18]: Estrutura do TR corrigida contra documento real assinado (modelo CGU/AGU DEZ/2025): sanções é a seção 7 e obrigatória, entra DISPOSIÇÕES FINAIS, garantia vira subtítulo de MODELO DE EXECUÇÃO e obrigações das partes saem do corpo para o anexo.
- [2026-09-18]: Novo fluxo em 4 etapas desenhado com o usuário (MCP → preço-alvo → pesquisa no Compras.gov → DFD/ETP/TR). Spec e plano em docs/superpowers/. As etapas 1 e 2 estão implementadas em `mcp_processo.py`; 3 e 4 têm spec própria a fazer.
- [2026-09-18]: Composição da mediana: o usuário parte do máximo de fontes e desabilita pelos extremos até chegar perto do alvo, mas **confirmou que manter 2-3 preços na combinação está correto** — o `compor_mediana` fica como está.
- [2026-09-18]: Prioridade dada pelo usuário: o que mais importa é a **pesquisa de preços no Compras.gov (etapa 3)** e o **MCP**. DFD/ETP/TR hoje são feitos em Word/Excel e transcritos à mão — a etapa 4 é a de menor urgência.
- [2026-09-18]: Alerta de CATMAT compartilhada passa a ser por item: a faixa parte do menor preço-alvo do grupo, quem está dentro recebe a justificativa de compartilhamento e só o divergente (ou o item sem alvo) é alertado. No pedido_exemplo os alertas caíram de 19 para 16 e o item legítimo deixou de ser acusado.
- [2026-09-18]: PRECO-02 (NFe do Portal da Transparência) descartado. A IN 65/2021, art. 5º, §1º manda priorizar os incisos I e II (mediana de sistemas oficiais e contratações similares); a NFe é o inciso V. Somado a isso, a API do Transparência não busca NF por produto — só por órgão/emitente/chave. Com painel + contratações + busca textual no PNCP, a NFe não acrescenta defensabilidade.
- [2026-09-18]: Planilha do processo passa a Arial 12 preto, sem cor: alerta se marca por negrito e pelo prefixo "ALERTA:" (mesmo padrão do DFD/ETP/TR).
- [2026-09-18]: PRECO-01 — busca textual no PNCP como última fonte quando a CATMAT não devolve preço. No pedido_exemplo a pesquisa passou de 5/7 para 7/7 itens com mediana. Cache por TERMO, não por CATMAT.
- [2026-09-18]: `compor_mediana` não compõe mais com fonte fora da faixa de 0,33 a 3x o alvo (antes voltava a usar todos os preços quando sobrava menos de duas na faixa). Sem fonte comparável não há mediana — e o alerta diz que a CATMAT não sustenta o alvo.
- [2026-09-18]: PRECO-03 — SICAF conferido só das fontes que compõem a mediana (o painel devolve até 100 fontes por item); fornecedor sem cadastro ativo vira alerta, nunca descarte automático.
- [2026-09-18]: `https://dadosabertos.compras.gov.br/v3/api-docs` publica o OpenAPI das 77 rotas — é a fonte para conferir parâmetros obrigatórios antes de supor assinatura.
- [2026-09-18]: Dados Abertos devolve HTTP 429 em rajadas e o relatório saía parcial parecendo completo (388 itens viravam 111). Regra adotada: repetir respeitando a espera anunciada e, se não recuperar, marcar `coleta_incompleta()` e avisar — número errado em relatório de execução é pior que erro.

- [2026-09-19]: Etapa 3 entregue em `pesquisa_compras.py` (ciclo MCP → cotação no Compras.gov → MCP). Reentrância obrigatória pelo livro-razão `<MCP>.cotacao.json`: o token vive 600 s e não há rota de renovação — `--renovar` de `compras_sessao.py` só testa candidatas e nenhuma responde 200.
- [2026-09-19]: `POST /v1/itens-cotacao/cotacao/{id}` **não devolve id nenhum** (só `mensagemPesquisaCompras`). Os ids dos itens vêm da leitura de volta paginada e são reconciliados pela tripla (descrição, CATMAT, quantidade); a cotação é lida também ANTES do POST, para não reclamar item que o usuário criou à mão. Casar por posição, como o plano previa, nunca funcionaria.
- [2026-09-19]: O ciclo **sincroniza o MCP antes** de levantar `SessaoAcabando`. Interrupção por token é o caso normal, e o que já foi cotado tem que estar na planilha ao fim da execução. Erro de verdade (`ErroDoCompras`, `McpAlterado`) sobe **sem** sincronizar: o estado do sistema do governo ficou em dúvida.
- [2026-09-19]: A OBS da linha do MCP passa a ser **recomposta**, não sobrescrita: a nota da rodada anterior sai, a conversão de embalagem (250 un → 25 cx, que justifica a quantidade no TR) e a referência do catálogo ficam. Item COTADO perde a frase "alvo pela mediana ..., sem preço de mercado".
- [2026-09-19]: O `PUT` de CATMAT vai com corpo `[]`. Três fontes discordam dessa rota (OpenAPI = consulta ao catálogo com `requestBody` obrigatório; `docs/apis_governo.md` = troca de CATMAT, observada no frontend; `srp_main.py` a chama sem corpo e `fase1_carpintaria_precos.py` manda o item relido). Recusa do backend **para o ciclo** em vez de virar "nenhum CATMAT serve" — é o primeiro uso real que resolve a divergência, e tem que ser barulhento.
- [2026-09-19]: Concluir a cotação continua sendo **ato do usuário, na tela**. O script para no rascunho pronto, baixa `<MCP>.cotacao.pdf` e imprime o bloco A REVISAR (itens PENDENTE, itens com Δ% fora da tolerância de 10%, itens com observação).

### Pending Todos

- ~~**Teste de fumaça da etapa 3 com o sistema real**~~ — FEITO em 2026-09-21 (cotações 1446911 e 1447174, UASG 744030). O ciclo rodou inteiro em 3 itens com preços de loja reais; **as 5 perguntas em aberto estão respondidas** em `docs/apis_governo.md`. Achados que viraram código: `dataCotacao` só em ISO com hora (`ba8914a`), teto de 12 meses na janela da busca imposto pelo próprio backend (`9c86922`), e o erro do Compras.gov passa a ser repetido na mensagem.
- **Apagar as cotações de teste 1446911 e 1447174** — o usuário autorizou; faltou token válido no fim da sessão. `DELETE /v1/cotacoes/{id}`.
- **Bug no otimizador de embalagem do `srp_main` (anterior à etapa 3, mas vai para a cotação).** Item "fita isolante 19mm x 20m": a OBS saiu "Mercado vende em rolo com 10 m (cada = 10 un). Otimizado: 1 ROLO", ou seja leu o comprimento em metros como contagem de unidades e transformou 5 rolos em 1. Quantidade errada em registro oficial — merece uma passada antes do primeiro MCP de verdade.
- **ATENÇÃO — carimbos de aprovação anteriores a `b9e8980` não valem mais.** `qtd_otm` e `un_otm` entraram em `CAMPOS_ASSINADOS` (editá-las mudava o que ia para o registro oficial sem invalidar a aprovação). Todo MCP já aprovado responde "o MCP foi alterado depois de aprovado": é só aprovar de novo. Se houver um `.cotacao.json` em curso junto, o par tem que recomeçar — não havia nenhum no repo quando a mudança entrou.
- Etapa 4 do fluxo (DFD/ETP/TR a partir do MCP aprovado e da aba PROCESSO): spec própria — a de menor urgência, segundo o usuário
- ~~Lacunas de teste encontradas na regeração do plano (comportamento documentado, sem guarda)~~ — RESOLVIDO em `e315b25`: as cinco mutações sobreviventes da varredura da etapa 3 têm teste que cai quando a guarda sai (CATMAT `None` não apaga o código já gravado; `compoeConsolidacao` ausente vale `True`; as três guardas de retomada; o pulo de `_tirar_da_composicao`)

- IN-02/IN-03/IN-04 da revisão da Fase 1 (informativos, não bloqueiam)
- `_arquivo/2026-09-16/` pode ser apagado quando o usuário confirmar
- Ampliar MARCAS_CONHECIDAS com as marcas recorrentes dos processos
- Rever a identificação de itens do `pedido_exemplo`: 4 itens caem na CATMAT genérica 322027 (a auditoria agora acusa)
- Verificar periodicamente se os demais endpoints do Dados Abertos mudaram de contrato como o 1_consultarMaterial

### Blockers/Concerns

- [Fase 3] `api/search` do PNCP não tem documentação oficial — cliente fino isolado + fallback para o scan atual é obrigatório (ver research/SUMMARY.md pitfall 1).
- [Fase 3] Usuário precisa cadastrar token gratuito do Portal da Transparência antes de iniciar a fonte de NFe.
- ~~[Fase 1] Estatística de mediana composta hoje sem testes~~ — RESOLVIDO no Plano 01-04 (29 testes pytest verdes cobrindo compor_mediana/estatisticas/simplificar_similares).

## Deferred Items

Items acknowledged and carried forward from previous milestone close:

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| *(none)* | | | |

## Session Continuity

Last session: 2026-09-21
Stopped at: Etapa 3 validada ao vivo (cotação 1447174, 3 itens, conta real UASG 744030) e `--painel` no ar — `<MCP>.painel.html`, razão + planilha numa página só de leitura, sem regra duplicada em JS. 687 testes verdes.
Pendências abertas, em ordem de urgência:
1. **Apagar as cotações de teste 1446911 e 1447174** (`DELETE /v1/cotacoes/{id}`) — autorizado pelo usuário; o token venceu antes. Precisa de `compras_sessao.py --capturar` novo.
2. **Bug do otimizador de embalagem do `srp_main`**: "rolo com 20 m" é lido como 20 unidades. A quantidade otimizada é exatamente a que entra no registro oficial — consertar ANTES do primeiro MCP de verdade.
3. **Reaprovar os MCPs existentes**: `CAMPOS_ASSINADOS` passou a incluir `un_otm` e `qtd_otm` (commit b9e8980), o que invalida todo carimbo anterior.
4. Etapa 4 (DFD/ETP/TR a partir do MCP aprovado) — a menos urgente para o usuário.
Resume file: None
