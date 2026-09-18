---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
current_phase: 3
current_phase_name: Pesquisa de Preços 2.0 — fontes oficiais + auditoria
status: executing
stopped_at: "Fase 3 concluída; MCP (etapas 1 e 2 do fluxo do processo) implementado e revisado. Próximo: etapa 3 (Compras.gov) ou etapa 4 (documentos a partir do MCP)"
last_updated: "2026-09-18T12:00:00.000Z"
last_activity: 2026-09-18
last_activity_desc: MCP implementado (mcp_processo.py) — spec, plano e 11 tasks por subagentes, 376 testes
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
**Current focus:** Phase 3 — Pesquisa de Preços 2.0 (bloqueada por insumos externos)

## Current Position

Phase: 3 — Pesquisa de Preços 2.0 — fontes oficiais + auditoria
Plan: Not started
Status: Em execução pelas frentes sem bloqueio — LIB-02, PRECO-05 e PRECO-04 concluídos; PRECO-02 segue esperando o token do Portal da Transparência e PRECO-01 depende de decidir sobre a api/search
Last activity: 2026-09-18 — PRECO-01 + faixa da mediana (278 testes)

Progress: [████████░░] 75%

Feito: LIB-02, PRECO-05 (modulo-contratacoes), descobridor de CATMAT, PRECO-04 (adesões de ARP, Lei 14.133 art. 86) e PRECO-03 (SICAF na auditoria). Restam PRECO-01 (api/search sem documentação) e PRECO-02 (bloqueado pelo token do Portal da Transparência).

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
- [2026-09-18]: Método de composição corrigido pelo usuário: ele mantém o MÁXIMO de fontes e desabilita PELOS EXTREMOS até a mediana chegar perto do alvo. O `compor_mediana` hoje escolhe a melhor combinação de 2-3 — pendente de correção (tarefa separada).
- [2026-09-18]: Alerta de CATMAT compartilhada passa a ser por item: a faixa parte do menor preço-alvo do grupo, quem está dentro recebe a justificativa de compartilhamento e só o divergente (ou o item sem alvo) é alertado. No pedido_exemplo os alertas caíram de 19 para 16 e o item legítimo deixou de ser acusado.
- [2026-09-18]: PRECO-02 (NFe do Portal da Transparência) descartado. A IN 65/2021, art. 5º, §1º manda priorizar os incisos I e II (mediana de sistemas oficiais e contratações similares); a NFe é o inciso V. Somado a isso, a API do Transparência não busca NF por produto — só por órgão/emitente/chave. Com painel + contratações + busca textual no PNCP, a NFe não acrescenta defensabilidade.
- [2026-09-18]: Planilha do processo passa a Arial 12 preto, sem cor: alerta se marca por negrito e pelo prefixo "ALERTA:" (mesmo padrão do DFD/ETP/TR).
- [2026-09-18]: PRECO-01 — busca textual no PNCP como última fonte quando a CATMAT não devolve preço. No pedido_exemplo a pesquisa passou de 5/7 para 7/7 itens com mediana. Cache por TERMO, não por CATMAT.
- [2026-09-18]: `compor_mediana` não compõe mais com fonte fora da faixa de 0,33 a 3x o alvo (antes voltava a usar todos os preços quando sobrava menos de duas na faixa). Sem fonte comparável não há mediana — e o alerta diz que a CATMAT não sustenta o alvo.
- [2026-09-18]: PRECO-03 — SICAF conferido só das fontes que compõem a mediana (o painel devolve até 100 fontes por item); fornecedor sem cadastro ativo vira alerta, nunca descarte automático.
- [2026-09-18]: `https://dadosabertos.compras.gov.br/v3/api-docs` publica o OpenAPI das 77 rotas — é a fonte para conferir parâmetros obrigatórios antes de supor assinatura.
- [2026-09-18]: Dados Abertos devolve HTTP 429 em rajadas e o relatório saía parcial parecendo completo (388 itens viravam 111). Regra adotada: repetir respeitando a espera anunciada e, se não recuperar, marcar `coleta_incompleta()` e avisar — número errado em relatório de execução é pior que erro.

### Pending Todos

- `compor_mediana` deve seguir o método real: manter o máximo de fontes e aparar pelos extremos até a mediana se aproximar do alvo (hoje escolhe a melhor combinação de 2-3, o oposto — e pior para a IN 65, que pede no mínimo 3)
- Etapa 3 do fluxo (criar a pesquisa no Compras.gov logado e sincronizar CATMAT/mediana no MCP): spec própria
- Etapa 4 do fluxo (DFD/ETP/TR a partir do MCP aprovado e da aba PROCESSO): spec própria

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

Last session: 2026-09-18
Stopped at: PRECO-03/04/05 concluídos e verificados contra a API real; próxima frente = PRECO-01/PRECO-02 (dependem de decisão e de token)
Resume file: None
