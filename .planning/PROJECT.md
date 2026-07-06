# DEV_Licita — Pesquisa de Preços 2.0 + Geração de Documentos

## What This Is

Automação do ciclo de licitação pública do CMASM (UASG 744030, Marinha do Brasil) sob a Lei 14.133/2021: do pedido de material bruto até DFD/ETP/TR, planilha de processo, pesquisa de preços conforme IN SEGES 65/2021 e monitoramento de execução de ARP. Usuário único: oficial encarregado dos processos, que opera via skills do Claude, scripts Python e ferramentas HTML standalone.

Este milestone moderniza a pesquisa de preços (novas fontes oficiais + trilha de auditoria) e fecha o buraco de geração automatizada de documentos (DFD/ETP/TR).

## Core Value

Pesquisa de preços por item, defensável perante auditoria (IN 65/2021), com o mínimo de trabalho manual — se todo o resto falhar, a mediana composta com fontes rastreáveis tem que estar certa.

## Requirements

### Validated

<!-- Inferidos do codebase existente (.planning/codebase/) -->

- ✓ Pedido (txt/xlsx) → planilha de processo com fórmulas vivas (`srp_main.py`) — existing
- ✓ Pesquisa de preços token-free por CATMAT via Dados Abertos, mediana composta ao preço-alvo (`precos_abertos.py`) — existing
- ✓ Pesquisa oficial SERPRO por item, resumível, com checkpoint de token 10min (`srp_por_item.py`, `srp_main.py --cotacao`) — existing
- ✓ Execução de ARP token-free: homologado + empenhado + saldo (`arp_abertos.py`, modulo-arp 2+4) — existing
- ✓ Ferramentas browser de scan PNCP (price lookup, carona finder) e cotação SERPRO (`tools/*.html`) — existing
- ✓ Referências normativas de redação DFD/ETP/TR/planilha (`skills/licitacao-publica/references/*.md`) — existing
- ✓ Extração de preço-alvo de links de e-commerce (WooCommerce Store API, JSON-LD, microdata) — existing

### Active

**Pesquisa de preços 2.0:**

- [ ] Migrar busca PNCP das ferramentas browser para `pncp.gov.br/api/search/` (busca textual oficial, CORS `*`, campo `tem_resultado`) — elimina scan cego + filtro client-side
- [ ] Fonte NFe: notas fiscais do Portal da Transparência (`/api-de-dados/notas-fiscais`, token `chave-api-dados`) como fonte de preço praticado
- [ ] Integrar módulos dadosabertos não usados: `modulo-fornecedor` (SICAF), `modulo-arp/5` (adesões/caronas por item), `modulo-contratacoes` (itens + resultados 14.133)
- [ ] Trilha de auditoria IN 65: registro persistido de fontes consultadas/habilitadas/desabilitadas com justificativa + mediana, exportado junto do xlsx
- [ ] Lib Python compartilhada para as fontes de preço (hoje 4 implementações duplicadas)

**Geração de documentos:**

- [ ] DFD gerado a partir do pedido processado (referência: `references/dfd.md`)
- [ ] ETP gerado (referência: `references/etp.md`)
- [ ] TR gerado com tabela de itens como Anexo I separado (referência: `references/tr.md`)
- [ ] Saída dupla: .docx (Calibri 12, cor preta/automática, sem cores/preenchimento em tabelas) + texto/markdown limpo para colar no compras.gov
- [ ] Linguagem: padrão AGU/INs, objetiva, técnica como engenheiro eletrônico militar; descrições por desempenho + "ou equivalente/superior" (art. 41, I)

### Out of Scope

- Mapa de Riscos — não selecionado para v1; candidato a milestone futuro
- Edital e Contrato administrativo — fase posterior do ciclo, sem referência normativa preparada; milestone futuro
- Consolidação das 7 ferramentas HTML em uma — melhoria de qualidade, não bloqueia o escopo; milestone futuro
- MCP server PNCP (base licinexus-mcp) — integração nativa Claude; milestone futuro
- Automação do lançamento final no Compras.gov.br — pesquisa de preços é ato administrativo vinculado ao CPF do oficial; execução final é sempre manual
- Robôs de lances / lado fornecedor — usuário é órgão comprador, não licitante

## Context

- **Cenário externo (verificado 06/07/2026):** Painel de Preços descontinuado (dados congelados jul/2025); `api/search` do PNCP funciona e tem CORS aberto (premissa antiga "busca textual quebrada" vale só para `q`/`termo` do endpoint de consulta); dadosabertos.compras.gov.br tem 15 módulos/77 endpoints (usamos ~3); SERPRO lançou Integra Compras (API comercial, jun/2026) — sinal de formalização do acesso programático.
- **Mercado:** Banco de Preços e Fonte de Preços dominam pesquisa de preços paga para órgãos; IA Econect já gera DFD/ETP/TR com IA. Nenhum open-source cobre a cascata IN 65 + mediana composta — o nicho deste projeto.
- **Codebase:** mapa em `.planning/codebase/`. Fraquezas conhecidas (CONCERNS.md): zero testes automatizados (mediana composta sem cobertura), tokens expostos em globais JS, `max_paginas=5` hardcoded, CATMAT hardcoded com colisões de keyword ("camera" antes de "camera ptz"), sem trilha de auditoria.
- **Skill global obsoleta:** `~/.claude/skills/licitacao-publica-v2/` é snapshot de maio/2026 sem scripts e sem caminho token-free — remover/sobrescrever para não concorrer com a versão do repo.
- **Preferências do usuário (de docs/meta/):** respostas diretas e concisas; sprints multi-sessão limitados por token SERPRO de 10min; scripts resumíveis; entregável padrão por processo: planilha unificada → mapa comparativo → ETP → TR → especificação técnica → DOCX.

## Constraints

- **Tech stack**: Python stdlib + openpyxl/requests/unidecode; HTML standalone sem servidor (CORS limita browser a PNCP/Anthropic); .docx via python-docx ou docx npm — ferramentas devem rodar offline/local
- **Legal**: IN SEGES 65/2021 — pesquisa por item, mín. 3 fontes (ou justificar), ≥1 governamental, outliers descartados com justificativa; Lei 14.133 arts. 18/23/40/41
- **Autenticação**: SERPRO Bearer ~10min capturado manualmente; Portal Transparência token gratuito server-side only; PNCP/dadosabertos sem token
- **Dados**: `tamanhoPagina` dadosabertos 10–500; quantidade PNCP em cotação sempre 1; nunca deletar fonte de preço (só desabilitar)
- **Idioma**: pt-BR em código, docs e interação
- **Formatação docs**: Calibri 12, preto, sem cores/formas em tabelas — texto será transposto ao compras.gov

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Usar `api/search` do PNCP apesar de não documentada oficialmente | Alimenta o frontend do portal (estável de fato); resolve o scan cego; CORS `*` | — Pending |
| NFe via Portal da Transparência como fonte de preço | Mesma família de fonte que diferencia o Banco de Preços; token grátis | — Pending |
| Saída dupla .docx + texto limpo | Processo exige arquivo formal; compras.gov descarta formatação ao colar | — Pending |
| Lib Python compartilhada antes de novas fontes | 4 implementações duplicadas de pesquisa de preço; nova fonte em cada uma multiplicaria o drift | — Pending |
| Mapa de Riscos, Edital, consolidação HTML e MCP ficam fora do v1 | Foco: fechar pesquisa 2.0 + docs; resto não bloqueia | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-07-06 after initialization*
