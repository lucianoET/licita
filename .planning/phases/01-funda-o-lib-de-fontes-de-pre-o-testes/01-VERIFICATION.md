---
phase: 01-funda-o-lib-de-fontes-de-pre-o-testes
verified: 2026-07-07T03:07:10Z
status: passed
score: 4/4 must-haves verified
behavior_unverified: 0
overrides_applied: 0
---

# Phase 1: Fundação — lib de fontes de preço + testes Verification Report

**Phase Goal:** A pesquisa de preço roda sobre uma lib única e testada, sem as 4 implementações duplicadas hoje existentes, e sem a skill global obsoleta concorrendo com a versão do repositório.
**Verified:** 2026-07-07T03:07:10Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths (ROADMAP Success Criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Fontes de preço duplicadas em `srp_main.py`, `precos_abertos.py`, `srp_por_item.py`, `fase1_carpintaria_precos.py` consumidas via lib compartilhada com interface comum | ✓ VERIFIED | Grep-confirmed direct calls: `srp_main.py` → `pa._parse_preco_br` (6 call sites), `pa.decode_jwt_exp` (2 sites); `fase1_carpintaria_precos.py` → `pa.decode_jwt_exp` (check_token removido, 0 defs); `srp_por_item.py` → `pa.compor_mediana`. All four files carry `import precos_abertos as pa`. `precos_abertos.py` itself defines the shared surface (`_parse_preco_br`, `decode_jwt_exp`, `estatisticas`, `compor_mediana`, `simplificar_similares`). No local re-implementations remain (`grep -n "^def _parse_preco_br\|^def decode_jwt\|^def token_valido"` on srp_main.py → empty; `grep "def check_token"` on fase1 → empty). |
| 2 | Mediana composta, parsing preço BR e consolidação CATMAT com pytest passando (`.venv/bin/python -m pytest tests/ -q`) | ✓ VERIFIED | Ran directly: `29 passed in 0.47s`. Coverage confirmed by name: `test_compor_mediana_*` (6 tests incl. single-price, all-outliers, sem-alvo), `test_parse_preco_br[...]` (8 parametrized cases incl. malformed `"R$"`, `""`, `None`, `"1.234.56"`), `test_simplificar_*` (3 tests incl. `alvo=0` zero-division guard), `test_*_consolidacao*` (6 tests on `srp_main._chave_consolidacao`). |
| 3 | Skill global `~/.claude/skills/licitacao-publica-v2` não existe mais | ✓ VERIFIED | `test ! -e ~/.claude/skills/licitacao-publica-v2` → confirmed absent. Repo skill intact: `skills/licitacao-publica/SKILL.md` and `skills/licitacao-publica/scripts/` both present. |
| 4 | Scripts migrados (`srp_main.py --abertos`, `precos_abertos.py`) produzem mesma pesquisa (`--selftest` verde) — regressão zero | ✓ VERIFIED | `precos_abertos.py --selftest` → `selftest OK`. `srp_main.py --selftest` → `selftest OK` (this selftest exercises `pa._parse_preco_br` via the same asserts that existed pre-migration — verified the assertions in srp_main.py lines 1161-1165 call `pa._parse_preco_br`, not a local copy). Note: the ROADMAP explicitly scopes this criterion to `srp_main.py --abertos` and `precos_abertos.py` only — it does not extend to `srp_por_item.py`'s SERPRO-mediana path, which Plan 03 Task 3 explicitly flagged as a non-regression-zero, human-approved behavior change (see Anti-Patterns section below for a related finding). |

**Score:** 4/4 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `.venv/` | Isolated test env, gitignored, pytest+openpyxl+requests | ✓ VERIFIED | `pytest 9.1.1` confirmed via `.venv/bin/python -m pytest --version`; `git status --porcelain .venv` empty; `.gitignore` line 3 `.venv/` |
| `skills/licitacao-publica/scripts/precos_abertos.py` | `_parse_preco_br`, `decode_jwt_exp`, zero-div guard | ✓ VERIFIED | All 3 functions/guard present and grep-confirmed at lines 76, 89, 160 |
| `skills/licitacao-publica/scripts/srp_main.py` | Uses `pa.*`, `_chave_consolidacao` extracted | ✓ VERIFIED | `_chave_consolidacao` def at line 603, called at line 631; local `_parse_preco_br`/`decode_jwt`/`token_valido` defs absent |
| `skills/licitacao-publica/scripts/fase1_carpintaria_precos.py` | Uses `pa.decode_jwt_exp`, `check_token` removed | ✓ VERIFIED | Import present line 31, call at line 200; no `def check_token` |
| `skills/licitacao-publica/scripts/srp_por_item.py` | Uses `pa.compor_mediana` | ✓ VERIFIED | Import line 13, call line 314 |
| `tests/conftest.py`, `tests/test_precos_abertos.py`, `tests/test_srp_main_consolidacao.py` | pytest suite | ✓ VERIFIED | All 3 files exist; 29 tests collected and passing |

### Key Link Verification

| From | To | Via | Status | Details |
|------|-----|-----|--------|---------|
| `srp_main.py` | `precos_abertos.py` | `import precos_abertos as pa` + `pa._parse_preco_br`/`pa.decode_jwt_exp` calls | WIRED | 8 call sites confirmed |
| `fase1_carpintaria_precos.py` | `precos_abertos.py` | `import precos_abertos as pa` + `pa.decode_jwt_exp` | WIRED | Call confirmed line 200 |
| `srp_por_item.py` | `precos_abertos.py` | `import precos_abertos as pa` + `pa.compor_mediana` | WIRED | Call confirmed line 314 |
| `tests/` | `skills/licitacao-publica/scripts/` | `conftest.py` `sys.path.insert` | WIRED | Suite collects and imports both `precos_abertos` and `srp_main` successfully |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| pytest suite green | `.venv/bin/python -m pytest tests/ -q` | `29 passed in 0.46s` | ✓ PASS |
| precos_abertos selftest green | `.venv/bin/python skills/licitacao-publica/scripts/precos_abertos.py --selftest` | `selftest OK` | ✓ PASS |
| srp_main selftest green (via pa.*) | `.venv/bin/python skills/licitacao-publica/scripts/srp_main.py --selftest` | `selftest OK` | ✓ PASS |
| Global skill absent | `test ! -e ~/.claude/skills/licitacao-publica-v2` | absent | ✓ PASS |
| Repo skill intact | `test -f skills/licitacao-publica/SKILL.md && test -d skills/licitacao-publica/scripts` | present | ✓ PASS |
| All phase commits exist in git history | `git cat-file -e <10 commit hashes from SUMMARYs>` | all 10 found | ✓ PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| LIB-01 | 01-02, 01-03 | Fontes de preço consumidas via lib Python compartilhada com interface comum, migrando as 4 implementações duplicadas | ✓ SATISFIED | `pa._parse_preco_br`, `pa.decode_jwt_exp`, `pa.compor_mediana` consumed by all 4 target files; local duplicate defs removed (grep-verified) |
| LIB-03 | 01-04 | Estatística de mediana composta, parsing de preço BR e consolidação CATMAT cobertas por testes pytest | ✓ SATISFIED | 29 tests passing, covering `compor_mediana`, `estatisticas`, `_parse_preco_br`, `simplificar_similares`, `_chave_consolidacao` |
| LIB-04 | 01-01 | Skill global obsoleta `~/.claude/skills/licitacao-publica-v2` removida | ✓ SATISFIED | Directory confirmed absent; repo skill confirmed intact |

**Traceability cross-check against REQUIREMENTS.md:** Phase 1 requirement IDs declared in plan frontmatter (LIB-01, LIB-03, LIB-04) match exactly the REQUIREMENTS.md traceability table row assignments for Phase 1 (`LIB-01 | Phase 1`, `LIB-03 | Phase 1`, `LIB-04 | Phase 1`). LIB-02 is correctly excluded — REQUIREMENTS.md maps it to Phase 2, not Phase 1. No orphaned requirements for this phase. REQUIREMENTS.md checkboxes for LIB-01/03/04 are marked `[x]`, consistent with this verification.

### Anti-Patterns Found

No debt markers (`TBD`/`FIXME`/`XXX`) or placeholder/stub patterns found in any of the 7 files touched by this phase (`precos_abertos.py`, `srp_main.py`, `srp_por_item.py`, `fase1_carpintaria_precos.py`, `tests/conftest.py`, `tests/test_precos_abertos.py`, `tests/test_srp_main_consolidacao.py`).

The phase's own code-review (`01-REVIEW.md`, status `issues_found`) flagged 1 critical and 7 warning findings. Per the phase scope, this verification checked whether any of these represent an unmet phase must-have (not a general code-quality re-review). Findings:

| ID | File | Severity | In scope of this phase's goal? | Verified independently |
|----|------|----------|-------------------------------|------------------------|
| CR-01 | `srp_por_item.py:415` | Critical (crash) | Reproduced independently: `pa.compor_mediana` returns `None` when `preco_alvo` is falsy, and `selecionar_fontes_para_item` now returns `med_sim=None` with status `"OK"` — a code path the pre-migration local calculation could never produce (confirmed via `git show acbb288` diff). **However**: cross-checked against the actual hardcoded `ITENS` table in `srp_por_item.py` (172 rows) — zero rows have `v_mercado == 0`, so this new path is currently unreachable with the script's real data. The separate, genuinely pre-existing crash (unconditional `f'{med:.2f}'` format when status is `SEM_FONTES`/`SEM_FONTES_VALIDAS`) predates this phase and is out of scope per this phase's success criteria (criterion 4 explicitly scopes regression-zero to `srp_main.py --abertos` and `precos_abertos.py` only, not `srp_por_item.py`'s SERPRO path — confirmed against ROADMAP.md verbatim text). |
| WR-01 | `srp_por_item.py:301-317` | Warning | Same script/path as above — explicitly outside criterion 4's regression-zero scope, and the underlying behavior change (SERPRO mediana composition) was approved via `checkpoint:human-verify` in Plan 03 Task 3 per its own SUMMARY, with the divergence documented and accepted. | Confirmed the checkpoint approval exists in 01-03-SUMMARY.md |
| WR-02 to WR-07, IN-01 to IN-06 | various | Warning/Info | Pre-existing or cosmetic (dead imports, docstring mismatches, unrelated Excel formula/token-in-source issues) — not tied to any of this phase's 4 success criteria. | Not independently blocking; left to code-review remediation track |

**Verdict:** None of the review findings invalidate a stated ROADMAP success criterion for this phase. CR-01/WR-01 are real and worth fixing, but they sit in `srp_por_item.py`'s SERPRO-mediana path, which the ROADMAP explicitly excludes from this phase's regression-zero requirement, and the new crash surface is not reachable by the script's actual data today. Recommend tracking CR-01 for a near-term fix (e.g. via `/gsd-audit-fix` or as a fast-follow) since it is a latent production risk, but it does not block this phase's goal achievement.

### Gaps Summary

No gaps found. All 4 ROADMAP success criteria are directly verified against the codebase (not inferred from SUMMARY claims): the shared lib interface is real and wired into all 4 previously-duplicated files, the pytest suite passes 29/29 with the required coverage areas, the obsolete global skill is confirmed absent from the filesystem while the repo skill remains intact, and both required selftests remain green. Requirement IDs LIB-01/LIB-03/LIB-04 are fully accounted for against REQUIREMENTS.md with no orphans. One critical code-review finding (CR-01) was independently reproduced and analyzed — it is real but out of this phase's explicit regression-zero scope and currently unreachable with production data; documented as a recommended follow-up rather than a phase blocker.

---

_Verified: 2026-07-07T03:07:10Z_
_Verifier: Claude (gsd-verifier)_
