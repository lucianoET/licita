---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
current_phase: 2
current_phase_name: Geração de documentos DFD/ETP/TR
status: planning
stopped_at: "Fase 1.1 concluída (56 testes verdes); repo limpo; Fase 2 (documentos) antecipada — iniciar planejamento"
last_updated: "2026-09-16T07:00:00.000Z"
last_activity: 2026-09-16
last_activity_desc: Limpeza do repo + Fase 1.1 (correções da revisão) + reordenação das fases
progress:
  total_phases: 4
  completed_phases: 2
  total_plans: 5
  completed_plans: 5
  percent: 50
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-07-06)

**Core value:** Pesquisa de preços por item, defensável perante auditoria (IN 65/2021), com o mínimo de trabalho manual — a mediana composta com fontes rastreáveis tem que estar certa.
**Current focus:** Phase 2 — Geração de documentos DFD/ETP/TR

## Current Position

Phase: 2 — Geração de documentos DFD/ETP/TR
Plan: Not started
Status: Ready to plan
Last activity: 2026-09-16 — limpeza do repo, Fase 1.1 concluída, Fases 2/3 trocadas

Progress: [█████░░░░░] 50%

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

### Pending Todos

- IN-02/IN-03/IN-04 da revisão da Fase 1 (informativos, não bloqueiam)
- Planilha do srp_main ainda usa Calibri e fonte vermelha de alerta — avaliar alinhar a Arial/preto se for anexada ao processo
- `_arquivo/2026-09-16/` pode ser apagado quando o usuário confirmar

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

Last session: 2026-09-16
Stopped at: Fase 1.1 concluída; próxima ação = planejar Fase 2 (documentos)
Resume file: .planning/phases/02-geracao-documentos/02-CONTEXT.md
