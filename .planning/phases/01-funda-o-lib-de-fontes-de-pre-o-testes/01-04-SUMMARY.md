---
phase: 01-funda-o-lib-de-fontes-de-pre-o-testes
plan: 04
subsystem: testing
tags: [python, pytest, precos-abertos, srp-main, mediana-composta, catmat]

# Dependency graph
requires:
  - phase: 01-funda-o-lib-de-fontes-de-pre-o-testes (Plano 01)
    provides: ".venv/ na raiz com pytest 9.1.1"
  - phase: 01-funda-o-lib-de-fontes-de-pre-o-testes (Plano 02)
    provides: "pa._parse_preco_br, pa.decode_jwt_exp, guarda zero-division em simplificar_similares"
  - phase: 01-funda-o-lib-de-fontes-de-pre-o-testes (Plano 03)
    provides: "srp_main._chave_consolidacao extraída como função pura"
provides:
  - "tests/ na raiz do repo (fora de skills/, não entra no .skill) com 29 testes verdes"
  - "cobertura pytest de estatisticas, compor_mediana, simplificar_similares, _parse_preco_br, decode_jwt_exp"
  - "cobertura pytest de srp_main._chave_consolidacao (consolidação por CATMAT)"
affects: [fase-2-fontes-de-preco, fase-3-documentos]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "tests/conftest.py com sys.path.insert para skills/licitacao-publica/scripts (mesmo padrão de import de produção)"
    - "Teste de caracterização para comportamento observado (não forçar correção fora do escopo): '1.234.56'→None, colapso M6/M8"
    - "@pytest.mark.parametrize para tabelas de entrada/saída (_parse_preco_br)"

key-files:
  created:
    - tests/conftest.py
    - tests/test_precos_abertos.py
    - tests/test_srp_main_consolidacao.py
  modified: []

key-decisions:
  - "Casos migrados do _selftest() viraram uma função test_* por bloco de assert (granularidade de falha), sem remover o _selftest() original — o --selftest continua funcionando como smoke check standalone sem pytest."
  - "'1.234.56' (ponto milhar sem vírgula decimal) fixado como teste de caracterização retornando None — comportamento real do parser atual; LIB-03 pede cobertura, não correção."
  - "Colapso indevido de itens sem modelo detectável (M6/M8 → mesma chave) fixado como GAP CONHECIDO por caracterização, com comentário instruindo inverter o assert quando a lógica for corrigida em fase futura."
  - "all-outliers em estatisticas: comprovado que a banda centrada na mediana bruta nunca produz validos vazio (a mediana está sempre dentro da própria banda) — teste assevera o contrato 'não quebra, retorna dict'; all-outliers real só ocorre em compor_mediana (banda vs alvo), coberto com pool vazio → fallback usa todos."

patterns-established:
  - "Layout tests/ na raiz: conftest.py único ponto de config (sem pytest.ini/pyproject nesta fase), testes por módulo-alvo"

requirements-completed: [LIB-03]

coverage:
  - id: D1
    description: "conftest.py insere skills/licitacao-publica/scripts no sys.path; import precos_abertos e srp_main funcionam da raiz"
    requirement: "LIB-03"
    verification:
      - kind: unit
        ref: ".venv/bin/python -m pytest tests/ -q (coleta e importa os 2 módulos)"
        status: pass
    human_judgment: false
  - id: D2
    description: "compor_mediana, estatisticas, _parse_preco_br, simplificar_similares e decode_jwt_exp cobertos: casos migrados do _selftest + bordas (all-outliers, single-price, zero-div alvo=0, '1.234.56', 'R$', '', None)"
    requirement: "LIB-03"
    verification:
      - kind: unit
        ref: ".venv/bin/python -m pytest tests/test_precos_abertos.py -q → 23 passed"
        status: pass
    human_judgment: false
  - id: D3
    description: "consolidação por CATMAT testada: modelos iguais consolidam, modelos diferentes não, CATMATs diferentes não; caso sem modelo detectável documentado como gap por caracterização"
    requirement: "LIB-03"
    verification:
      - kind: unit
        ref: ".venv/bin/python -m pytest tests/test_srp_main_consolidacao.py -q → 6 passed"
        status: pass
    human_judgment: false

duration: ~15min (inclui retomada após queda de API entre Task 1 e Task 2)
completed: 2026-07-06
status: complete
---

# Phase 1 Plan 4: Primeira suíte pytest — funções puras + consolidação CATMAT Summary

**29 testes pytest verdes cobrindo a mediana composta (o cálculo mais crítico do sistema, defensável perante IN 65), parsing de preço BR, decode informativo de JWT e consolidação por CATMAT — asserções dos _selftest migradas 1:1 mais as bordas de CONCERNS.md/RESEARCH (all-outliers, single-price, zero-div, malformados), incluindo 2 testes de caracterização que fixam gaps conhecidos sem corrigi-los.**

## Performance

- **Duration:** ~15 min (execução; houve queda de API entre Task 1 e Task 2, retomada sem retrabalho)
- **Tasks:** 3
- **Files created:** 3 (`tests/conftest.py`, `tests/test_precos_abertos.py`, `tests/test_srp_main_consolidacao.py`)

## Accomplishments
- `tests/conftest.py`: único ponto de config de teste, replica o padrão de `sys.path.insert` de produção (srp_main.py) — sem pytest.ini/pyproject nesta fase
- `tests/test_precos_abertos.py` (23 testes): migra cada bloco de assert do `_selftest()` para função `test_*` própria + bordas novas — all-outliers em `compor_mediana` (pool vazio → fallback), single-price (`n==1`), `alvo=0` em `simplificar_similares` sem `ZeroDivisionError` (T-02-DOS), `_parse_preco_br` parametrizado com malformados `"R$"`/`""`/`None`/`"1.234.56"` (T-04-VAL), `decode_jwt_exp` com token sintético válido e inválido
- `tests/test_srp_main_consolidacao.py` (6 testes): regra "por item, nunca por bloco" — mesmo modelo consolida, modelos diferentes não, CATMATs diferentes nunca; gap do colapso sem modelo detectável fixado por caracterização
- Suíte inteira: `.venv/bin/python -m pytest tests/ -q` → **29 passed**

## Task Commits

Each task was committed atomically:

1. **Task 1: tests/conftest.py com sys.path da lib** - `85e0481` (feat)
2. **Task 2: test_precos_abertos.py — funções puras + bordas** - `c873887` (test)
3. **Task 3: test_srp_main_consolidacao.py — consolidação por CATMAT** - `ddf263c` (test)

_Tasks 2-3 marcadas `tdd="true"` no plano, mas são testes de caracterização de código já existente (Planos 02-03): não há ciclo RED→GREEN — os testes nascem verdes por definição, asserindo o comportamento real observado (verificado interativamente antes de fixar cada assert)._

## Files Created/Modified
- `tests/conftest.py` — sys.path para `skills/licitacao-publica/scripts`
- `tests/test_precos_abertos.py` — 23 testes: `estatisticas`, `compor_mediana`, `simplificar_similares`, `_parse_preco_br`, `decode_jwt_exp`
- `tests/test_srp_main_consolidacao.py` — 6 testes: `srp_main._chave_consolidacao`

## Decisions Made
- **`"1.234.56"` → `None` fixado por caracterização:** o parser atual não trata ponto-milhar-sem-vírgula (sem `,` na string, nenhum replace ocorre, `float("1.234.56")` lança `ValueError`). Documentado em comentário no teste; correção fica para quando algum requisito pedir.
- **Colapso M6/M8 fixado como GAP CONHECIDO:** specs de 1 dígito ("M6"/"M8") não casam o regex de modelo (`\d{2,6}`) e os tokens curtos são descartados pelo fallback por palavras (len>=4) → mesma chave → colapso indevido. Teste assevera `k1 == k2` com comentário mandando inverter para `!=` quando a consolidação for corrigida — trava regressão silenciosa nos dois sentidos.
- **all-outliers em `estatisticas` é matematicamente inalcançável** (banda centrada na mediana bruta sempre contém a própria mediana): teste cobre o contrato "dispersão extrema não quebra"; o all-outliers real (banda vs alvo) está coberto em `compor_mediana`.
- **`_selftest()` mantido** em `precos_abertos.py` como smoke check standalone sem pytest — a migração é aditiva, não substitutiva.

## Deviations from Plan

None - plan executado exatamente como escrito. A única ocorrência operacional foi a queda de API entre a Task 1 e a Task 2 (commit `85e0481` já persistido); retomada pelo coordenador sem retrabalho nem perda de estado.

## Issues Encountered
- Nenhum problema de código. Interrupção de sessão (erro de API) após o commit da Task 1 — estado em disco íntegro, retomada limpa.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Fase 1 completa (4/4 planos): lib `precos_abertos` formalizada, 3 scripts migrados, suíte pytest verde — a Fase 2 (fontes novas: api/search PNCP, NFe, módulos dadosabertos) pode alterar as fontes de preço com regressão travada pelos testes da mediana composta.
- Gaps documentados para fases futuras: parser `"1.234.56"`, colapso de consolidação sem modelo detectável, e os known issues do 01-03 (`srp_por_item.py` com `save_state()` em import e STATE hardcoded — por isso `srp_por_item` NÃO é importado nos testes).

---
*Phase: 01-funda-o-lib-de-fontes-de-pre-o-testes*
*Completed: 2026-07-06*

## Self-Check: PASSED

- FOUND: tests/conftest.py
- FOUND: tests/test_precos_abertos.py
- FOUND: tests/test_srp_main_consolidacao.py
- FOUND commit: 85e0481
- FOUND commit: c873887
- FOUND commit: ddf263c
- Suíte: 29 passed
