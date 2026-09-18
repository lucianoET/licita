# Roadmap: DEV_Licita — Pesquisa de Preços 2.0 + Geração de Documentos

## Overview

O projeto já cobre pedido→planilha→pesquisa de preços→PNCP→execução de ARP. Este milestone fecha duas lacunas: modernizar a pesquisa de preços (novas fontes oficiais + trilha de auditoria IN 65) e gerar automaticamente DFD/ETP/TR. O caminho começa consolidando as 4 implementações duplicadas de fonte de preço numa lib única e testada (sem isso, cada fonte nova seria escrita 4 vezes e a mediana composta seguiria sem cobertura de testes — o maior risco de regressão do sistema). Com a fundação pronta, a pesquisa de preços ganha as fontes novas (busca textual PNCP, NFe do Portal da Transparência, SICAF, adesões de ARP, contratações 14.133) e a trilha de auditoria que torna o processo defensável. Por decisão de 2026-09-16 a geração de documentos vem antes (Fase 2), pois não depende das fontes novas e a Fase 3 tem bloqueios externos (token do Portal da Transparência, `api/search` sem documentação). A geração de documentos usa o pedido já processado e as referências normativas existentes para produzir DFD/ETP/TR como rascunho para revisão do oficial.

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Fundação — lib de fontes de preço + testes** - Consolida as 4 implementações duplicadas numa lib Python testada e remove a skill global obsoleta (completed 2026-07-07)
- [x] **Phase 1.1: Correções da revisão da Fase 1** *(INSERTED)* - CR-01 + WR-01..07 corrigidos com testes (completed 2026-09-16)
- [x] **Phase 2: Geração de documentos DFD/ETP/TR** - Gera DFD/ETP/TR a partir do pedido processado, em .docx e texto limpo, como rascunho para revisão *(antecipada em 2026-09-16; completed 2026-09-17)*
- [ ] **Phase 3: Pesquisa de Preços 2.0 — fontes oficiais + auditoria** - Adiciona fontes novas (PNCP busca textual, NFe, SICAF, caronas, contratações 14.133) com trilha de auditoria IN 65

## Phase Details

### Phase 1: Fundação — lib de fontes de preço + testes

**Goal**: A pesquisa de preço roda sobre uma lib única e testada, sem as 4 implementações duplicadas hoje existentes, e sem a skill global obsoleta concorrendo com a versão do repositório.
**Depends on**: Nothing (first phase)
**Requirements**: LIB-01, LIB-03, LIB-04
**Success Criteria** (what must be TRUE):

  1. As fontes de preço hoje duplicadas em `srp_main.py`, `precos_abertos.py`, `srp_por_item.py` e `fase1_carpintaria_precos.py` são consumidas via uma lib Python compartilhada com interface comum (consulta → preços normalizados + metadados de origem)
  2. A composição de mediana, o parsing de preço BR e a consolidação por CATMAT têm testes pytest cobrindo os casos existentes, e esses testes passam
  3. A skill global `~/.claude/skills/licitacao-publica-v2` não existe mais no ambiente
  4. Os scripts migrados (`srp_main.py --abertos`, `precos_abertos.py`) continuam produzindo a mesma pesquisa de preço (mesmas fontes, mesma mediana) de antes da migração para a lib

**Plans**: 4/4 plans complete
**Wave 1**

- [x] 01-01-PLAN.md — Ambiente de teste (.venv/PEP 668) + remover skill global obsoleta (LIB-04)

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 01-02-PLAN.md — Elevar precos_abertos.py a lib compartilhada (_parse_preco_br, decode_jwt_exp, guarda zero-div) (LIB-01)

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 01-03-PLAN.md — Migrar srp_main.py/srp_por_item.py/fase1 para consumir a lib (LIB-01)

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 01-04-PLAN.md — Suíte pytest: mediana composta, parsing BR, consolidação CATMAT (LIB-03)

### Phase 1.1: Correções da revisão da Fase 1 (INSERTED)

**Goal**: Nenhum achado crítico/warning do `01-REVIEW.md` segue aberto antes de construir em cima da lib.
**Depends on**: Phase 1
**Status**: Complete (2026-09-16) — commit `7c14d86`, suíte 29 → 56 testes verdes.

- CR-01 `srp_por_item` não quebra com mediana `None`; WR-07 estado corrompido aborta
- WR-01 fontes habilitadas na API == fontes da mediana composta (≥1 governamental mantida) — `planejar_fontes()`
- WR-02/03/04 `srp_main`: abraçadeira, planilha sem texto em coluna numérica, id do item pela resposta do POST
- WR-05/06 `fase1`: CV ausente; token por `SERPRO_TOKEN`/argv
- `srp_por_item` só executa em `main()` (import seguro; estado em `srp_state_<cot>.json` no cwd)
- Ficam abertos (info): IN-02 formatos `1,234.56`/`1.049`, IN-03 nome `mediana_bruta`, IN-04 docstring

### Phase 2: Geração de documentos DFD/ETP/TR

**Goal**: A partir do pedido já processado, o usuário gera DFD, ETP e TR prontos para revisão e colagem no compras.gov, no padrão de redação AGU/INs.
**Depends on**: Phase 1
**Requirements**: DOC-01, DOC-02, DOC-03, DOC-04, DOC-05
**Success Criteria** (what must be TRUE):

  1. Usuário gera um DFD a partir do pedido processado seguindo as regras de `references/dfd.md`
  2. Usuário gera um ETP a partir do pedido processado seguindo as regras de `references/etp.md`
  3. Usuário gera um TR com a tabela de itens apresentada como Anexo I separado, seguindo `references/tr.md`
  4. Cada documento (DFD, ETP, TR) sai em dois formatos: .docx (Arial 12, cor preta/automática, sem cores/preenchimento em tabelas) e markdown/texto limpo pronto para colar no compras.gov
  5. Os documentos usam descrições por desempenho com "ou equivalente/superior" (art. 41, I) e são explicitamente marcados como rascunho para revisão do oficial antes de qualquer uso oficial

**Plans**: 1/1 complete

- [x] 02-01-PLAN.md — docs_processo.py (validar, texto puro, docx, Anexo I, CLI) + skill/referências

### Phase 3: Pesquisa de Preços 2.0 — fontes oficiais + auditoria

**Goal**: A pesquisa de preço por item cobre as fontes oficiais que faltavam (busca textual do PNCP, notas fiscais, SICAF, caronas de ARP, contratações 14.133) e toda pesquisa gera uma trilha de auditoria defensável perante a IN 65/2021.
**Depends on**: Phase 1 (independente da Fase 2)
**Requirements**: PRECO-01, PRECO-02, PRECO-03, PRECO-04, PRECO-05, LIB-02
**Success Criteria** (what must be TRUE):

  1. Usuário busca contratações no PNCP por texto livre via `pncp.gov.br/api/search/` (filtrando por `tem_resultado`) tanto nas ferramentas standalone quanto via CLI, com fallback automático ao scan atual de `contratacoes/publicacao` quando a busca textual falha
  2. Usuário obtém preços praticados extraídos de notas fiscais do Portal da Transparência como fonte adicional na pesquisa em Python
  3. Usuário consulta a situação SICAF de um fornecedor de uma fonte de preço e visualiza as adesões/caronas por item de uma ARP na análise de execução
  4. Usuário obtém itens e resultados homologados de contratações sob a Lei 14.133 via `modulo-contratacoes`, sem depender de scan no browser
  5. Toda pesquisa de preço concluída gera um registro de auditoria (fontes consultadas, habilitadas/desabilitadas com justificativa, mediana resultante) persistido e exportado junto do xlsx do processo

**Plans**: em execução (sem plano formal por enquanto)

- [x] Correção: `modulo-pesquisa-preco/1_consultarMaterial` exige `tipo`+`codigo` (404 desde 2026-09)
- [x] LIB-02 — trilha de auditoria IN 65 (aba FONTES + JSON)
- [x] PRECO-05 — itens/resultados homologados via `modulo-contratacoes`
- [x] PRECO-04 — adesões de ARP por item (limites do art. 86 conferidos)
- [x] PRECO-03 — situação SICAF do fornecedor das fontes da mediana
- [x] PRECO-01 — busca textual PNCP (contrato mapeado ao vivo + fallback para o scan)
- [~] PRECO-02 — NFe do Portal da Transparência — **descartado** (IN 65/2021, art. 5º, §1º: prioridade é dos incisos I e II; a NFe é o inciso V, e a API do Transparência não busca por produto. Com mediana do painel + contratações + busca textual no PNCP, não acrescenta defensabilidade)

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 1.1 → 2 → 3

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Fundação — lib de fontes de preço + testes | 4/4 | Complete    | 2026-07-07 |
| 1.1 Correções da revisão da Fase 1 | 1/1 | Complete | 2026-09-16 |
| 2. Geração de documentos DFD/ETP/TR | 1/1 | Complete | 2026-09-17 |
| 3. Pesquisa de Preços 2.0 — fontes oficiais + auditoria | 2/7 | In progress | - |
