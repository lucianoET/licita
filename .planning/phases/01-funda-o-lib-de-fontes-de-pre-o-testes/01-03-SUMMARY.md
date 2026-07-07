---
phase: 01-funda-o-lib-de-fontes-de-pre-o-testes
plan: 03
subsystem: pricing-lib
tags: [python, refatoracao, precos-abertos, serpro, jwt, mediana-composta]

# Dependency graph
requires:
  - phase: 01-funda-o-lib-de-fontes-de-pre-o-testes (Plano 02)
    provides: "pa._parse_preco_br, pa.decode_jwt_exp e pa.compor_mediana em precos_abertos.py"
provides:
  - "srp_main.py sem definições locais de _parse_preco_br/decode_jwt/token_valido (consome pa.*)"
  - "srp_main._chave_consolidacao(catmat, entrada_original, produto) -> str — função pura testável"
  - "fase1_carpintaria_precos.py sem check_token local (consome pa.decode_jwt_exp)"
  - "srp_por_item.py::selecionar_fontes_para_item compõe mediana estimada via pa.compor_mediana"
affects: [01-04, srp_main.py, srp_por_item.py, fase1_carpintaria_precos.py]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Import de lib local: sys.path.insert(0, dirname(abspath(__file__))) + import precos_abertos as pa (agora nos 3 scripts)"
    - "Composição de mediana ao alvo delegada exclusivamente a pa.compor_mediana (formato {mediana, selecionados, n, delta_alvo_pct})"

key-files:
  created: []
  modified:
    - skills/licitacao-publica/scripts/srp_main.py
    - skills/licitacao-publica/scripts/fase1_carpintaria_precos.py
    - skills/licitacao-publica/scripts/srp_por_item.py

key-decisions:
  - "Task 3 (mudança de mediana SERPRO) aprovada pelo usuário SEM teste ao vivo: teste e2e/read-only na API SERPRO foi bloqueado pelo classificador de permissões (credencial via mensagem de coordenador) e o token expirou; aprovação baseada em análise estática (o valor é só log/fallback — a mediana oficial vem sempre do GET /v1/itens-cotacao/{iid}) + 3 casos sintéticos comparativos."
  - "Quando a fonte governamental está distante do alvo, pa.compor_mediana pode excluí-la da COMPOSIÇÃO estimada (2 privadas mais próximas), embora ela continue HABILITADA na cotação SERPRO — divergência de filosofia documentada e aceita no checkpoint."

patterns-established:
  - "_chave_consolidacao como função pura de módulo — modelo para extrair lógica inline de processar_pedido em unidades testáveis (Plano 04)"

requirements-completed: [LIB-01]

coverage:
  - id: D1
    description: "srp_main.py consome pa._parse_preco_br e pa.decode_jwt_exp; sem definições locais; --selftest verde"
    requirement: "LIB-01"
    verification:
      - kind: unit
        ref: ".venv/bin/python skills/licitacao-publica/scripts/srp_main.py --selftest + greps de ausência de def _parse_preco_br/decode_jwt"
        status: pass
    human_judgment: false
  - id: D2
    description: "_chave_consolidacao extraída como função pura chamável, lógica idêntica ao bloco inline anterior"
    requirement: "LIB-01"
    verification:
      - kind: unit
        ref: "python -c \"import srp_main; assert callable(srp_main._chave_consolidacao)\""
        status: pass
    human_judgment: false
  - id: D3
    description: "fase1_carpintaria_precos.py sem check_token, com import precos_abertos as pa, sintaxe OK"
    requirement: "LIB-01"
    verification:
      - kind: unit
        ref: "ast.parse + grep -c 'def check_token' == 0 + grep 'import precos_abertos as pa'"
        status: pass
    human_judgment: false
  - id: D4
    description: "srp_por_item.py delega composição de mediana estimada a pa.compor_mediana, seleção de fontes preservada"
    requirement: "LIB-01"
    verification:
      - kind: manual
        ref: "checkpoint:human-verify — aprovado pelo usuário ('aprovado sem teste ao vivo') com base em análise estática + 3 casos sintéticos"
        status: pass
    human_judgment: true

duration: ~45min (inclui 2 rodadas de checkpoint humano)
completed: 2026-07-06
status: complete
---

# Phase 1 Plan 3: Migrar os 3 scripts para a lib precos_abertos Summary

**srp_main.py, fase1_carpintaria_precos.py e srp_por_item.py param de reimplementar parsing de preço BR, decode de JWT e composição de mediana — passam a consumir pa._parse_preco_br/pa.decode_jwt_exp/pa.compor_mediana; _chave_consolidacao extraída como função pura para o Plano 04 testar.**

## Performance

- **Duration:** ~45 min (execução de código ~15 min; restante em checkpoints humanos da Task 3)
- **Tasks:** 3 (2 auto + 1 checkpoint:human-verify)
- **Files modified:** 3

## Accomplishments
- `srp_main.py`: removidas as definições locais de `_parse_preco_br`, `decode_jwt` e `token_valido`; todos os chamadores (incl. `--selftest`) usam `pa.*`; caminho `--abertos` intocado (regressão-zero, critério 4 da fase)
- `srp_main._chave_consolidacao(catmat, entrada_original, produto)` extraída de `processar_pedido` com lógica idêntica (regex de modelo → fallback 3 palavras len>=4 ordenadas) — pré-requisito do Plano 04
- `fase1_carpintaria_precos.py`: `check_token` local removido; `pa.decode_jwt_exp(TOKEN)` no lugar, mesmo contrato (segundos restantes, negativo = expirado)
- `srp_por_item.py`: `selecionar_fontes_para_item` compõe a mediana estimada via `pa.compor_mediana` (busca combinatória canônica ao alvo) em vez da mediana simples local; seleção de fontes (banda 0.30–3.0 + ≥1 governamental) preservada

## Task Commits

Each task was committed atomically:

1. **Task 1: Migrar srp_main.py para pa.* e extrair _chave_consolidacao** - `92378af` (refactor)
2. **Task 2: Migrar fase1_carpintaria_precos.py::check_token para pa.decode_jwt_exp** - `cadcdaf` (refactor)
3. **Task 3: Delegar composição de mediana de srp_por_item.py a pa.compor_mediana** - `acbb288` (refactor, atrás de checkpoint:human-verify aprovado)

## Files Created/Modified
- `skills/licitacao-publica/scripts/srp_main.py` — −3 funções locais, +`_chave_consolidacao` pura; chamadas via `pa.*`
- `skills/licitacao-publica/scripts/fase1_carpintaria_precos.py` — −`check_token`; +import `precos_abertos as pa`
- `skills/licitacao-publica/scripts/srp_por_item.py` — +import `pa`; `med_sim` local → `pa.compor_mediana`

## Decisions Made
- **Aprovação da Task 3 sem teste ao vivo (decisão do usuário no checkpoint):** o rastreamento de código mostrou que o retorno de `selecionar_fontes_para_item` é apenas estimativa de log/fallback — `processar_item` (PASSO 5) sempre sobrescreve com a mediana oficial de `GET /v1/itens-cotacao/{iid}` calculada pelo backend SERPRO. Logo a mudança não altera a mediana que vai à planilha quando a API responde normalmente. 3 casos sintéticos confirmaram comportamento compatível com a metodologia (mediana ≥/próxima ao alvo).
- **Divergência de filosofia aceita:** com fonte governamental distante do alvo, `pa.compor_mediana` pode excluí-la da composição estimada (fica só nas 2 privadas mais próximas), embora a fonte continue habilitada na cotação. Aceito por ser só estimativa.

## Deviations from Plan

### Checkpoint da Task 3 — teste ao vivo não realizado

- **Found during:** Task 3 (checkpoint:human-verify)
- **Issue:** O usuário forneceu token SERPRO para teste ponta a ponta, mas (a) o classificador de permissões do Claude Code bloqueou tanto o teste com PUTs quanto o read-only (credencial autorizada via mensagem de coordenador, não do usuário na sessão), e (b) quando reexecutado na sessão principal com autorização direta, o token expirou (-91s) antes de completar.
- **Resolution:** Usuário aprovou explicitamente ("aprovado sem teste ao vivo") com base na análise estática (valor é só log/fallback) + casos sintéticos. Task 3 commitada após a aprovação.
- **Commit:** `acbb288`

## Known Issues (fora do escopo — candidatos ao Plano 01-04 ou fase futura)

Achados durante o teste abortado, **não corrigidos neste plano** (deliberadamente — fora do escopo):

1. **`srp_por_item.py` executa `save_state(state)` em nível de módulo** (~linha 422) — side effect no import: importar o módulo (ex.: em testes) dispara escrita de estado.
2. **`STATE` com caminho hardcoded `/home/claude/srp_state_1192104.json`** (linha 24) — quebra fora daquele ambiente original; deveria ser relativo ao cwd ou parametrizado.

## Issues Encountered
- Bloqueio de permissões para chamadas à API SERPRO de produção com credencial repassada por coordenador (ver Deviations) — comportamento correto do sistema de permissões, contornado da forma legítima: decisão devolvida ao usuário.

## User Setup Required
None — nenhuma configuração externa adicional.

## Next Phase Readiness
- Plano 04 pode testar `srp_main._chave_consolidacao` diretamente (função pura) e as funções de `precos_abertos` sem rede.
- Nenhum decode/parse de preço duplicado restante nos 3 scripts (LIB-01 concluído no lado dos consumidores).
- Known issues 1-2 acima (side effect de import e STATE hardcoded em `srp_por_item.py`) documentados para triagem no 01-04 ou fase futura — relevantes se o 01-04 quiser importar `srp_por_item` em testes.

---
*Phase: 01-funda-o-lib-de-fontes-de-pre-o-testes*
*Completed: 2026-07-06*

## Self-Check: PASSED

- FOUND: skills/licitacao-publica/scripts/srp_main.py
- FOUND: skills/licitacao-publica/scripts/fase1_carpintaria_precos.py
- FOUND: skills/licitacao-publica/scripts/srp_por_item.py
- FOUND commit: 92378af
- FOUND commit: cadcdaf
- FOUND commit: acbb288
