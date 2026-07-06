# Testing Patterns

**Analysis Date:** 2026-07-06

## Test Framework

**Status:** No automated test suite present

- No test runner configured (no pytest, unittest discovery, or Jest/Vitest config)
- No test files (`.test.py`, `.spec.js`, etc.) in repository
- Scripts run directly via command-line invocation
- Validation via built-in `--selftest` flags in some scripts

**Run Commands:**
```bash
# Scripts are executed directly, no test harness
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt
python skills/licitacao-publica/scripts/precos_abertos.py --selftest
python skills/analise-arp/scripts/arp_abertos.py --selftest

# No coverage tool configured
```

## Test File Organization

**Location:** Not applicable — no test files exist

**Naming:** If tests were added, follow convention:
- `test_[script_name].py` (e.g., `test_srp_main.py`, `test_precos_abertos.py`)
- Place in same directory as source files (`scripts/` subdirectories)

**Structure:** No existing pattern; follow Python unittest or pytest convention if added

## Selftest Pattern

**Framework:** Inline `_selftest()` function with `--selftest` CLI flag

**Pattern observed in `precos_abertos.py`:**
```python
def _selftest():
    """Offline validation: hardcoded inputs, assert outputs."""
    precos = [100, 120, 150, 180, 200]
    validos = [v for v in precos if 100/3 <= v <= 100*3]  # outlier filter
    med = statistics.median(validos)
    assert med == 150.0, f"Expected 150, got {med}"
    print("selftest OK")

if __name__ == "__main__":
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    # ... normal execution
```

**Pattern in `arp_abertos.py`:**
```python
def _selftest():
    linhas = [
        {"ata": "1/24", "qtd_homologada": 100.0, "qtd_empenhada": 40.0, "valor_unit": 10.0},
        {"ata": "1/24", "qtd_homologada": 50.0, "qtd_empenhada": 0.0, "valor_unit": 20.0},
    ]
    for l in linhas:
        l["valor_empenhado"] = round(l["qtd_empenhada"] * l["valor_unit"], 2)
    k = kpis(linhas)
    assert k["valor_homologado_total"] == 2000.0, k
    assert k["valor_empenhado_total"] == 400.0, k
    assert k["pct_executado_financeiro"] == 20.0, k
    print("selftest OK")
```

**Characteristics:**
- No external test framework dependency
- Test data: Hardcoded Python dicts/lists
- Assertions: Built-in `assert` statements
- Isolation: Runs offline with static inputs
- Exit: Prints "selftest OK" and returns early

## Mocking

**Framework:** None observed

**Pattern:** Data validation substitutes for mocking
- Price data: Validated with range checks (e.g., `1 < v < 1_000_000`)
- API responses: Simulated with hardcoded JSON structures in selftests
- No mocking library (unittest.mock, pytest-mock) used

## Fixtures and Factories

**Test Data Location:**
- `examples/pedido_exemplo.txt`: Sample request for manual testing
- `examples/samples/`: Generated output files (.xlsx, .docx) for validation
- Hardcoded lists in scripts: `CATMAT_DB`, `ITENS`, `CATALOGO` dicts act as fixtures

**Data Validation Pattern:**
```python
# From precos_abertos.py: filter outliers
precos = _precos(fontes)  # list of prices
if not precos:
    return None
bruta = statistics.median(precos)
validos = [v for v in precos if bruta / margem_outlier <= v <= bruta * margem_outlier] or precos
```

**No factory pattern:** Dicts created inline (`{k: v for k, v in ...}`)

## Coverage

**Requirements:** None enforced

**Coverage Tools:** None configured (no pytest-cov, coverage.py)

**View Coverage:** Not applicable — no test suite to measure

## Test Types

**Unit Tests:**
- Not formalized, but `_selftest()` functions validate individual components
- Example: `precos_abertos.py --selftest` validates median composition logic without network

**Integration Tests:**
- Manual: Run scripts with sample data (`srp_main.py examples/pedido_exemplo.txt`)
- Checkpoint strategy: `srp_main.py` saves spreadsheet after each item as a checkpoint for resumability
- Scripts resume from JSON state files (`srp_state_*.json`) for manual retesting

**E2E Tests:**
- Not automated
- Manual workflow: Process sample request → generate spreadsheet → verify output columns and values
- Browser tools: `srp_licitacao.html` tested manually with --selftest not available (client-side only)

**Validation Mechanisms:**
- Price range validation: `_preco_br_parse()` rejects invalid formats
- API response validation: Check for `_err` key in returned dict; print to stderr and continue
- Data shape validation: Column header lookup and default fallback for missing columns

## Common Patterns

**Async Testing:**
- Not applicable (no async code in codebase)
- Sequential: Scripts process items in order, checkpoint after each

**Error Testing:**
- Implicit: Try-except blocks return error dict; tests check for `_err` key
- Silent failures: `except Exception: pass` with `return None` fallback
- Example from `extrair_preco_link()`:
  ```python
  try:
      html = _fetch_txt(url, timeout)
      conf = _precos_de_html(html)
      if conf:
          preco = min(conf)
  except Exception:
      preco = None
  _PRECO_CACHE[url] = preco
  return preco
  ```

**State Validation:**
- Token expiry check: `token_valido()` returns seconds remaining; scripts warn if <60 sec
- Pagination state: Track `paginasRestantes` to break loop early
- Example from `coletar_precos()`:
  ```python
  for pagina in range(1, max_paginas + 1):
      d = _get(endpoint, {...})
      if d.get("_err"):
          print(f"  ! erro: {d['_err']}", file=sys.stderr)
          break
      res = d.get("resultado") or []
      if d.get("paginasRestantes", 0) <= 0 or not res:
          break
  ```

## Testing Best Practices to Follow

**When adding tests:**
1. Add `--selftest` flag to argparse (if script is a CLI tool)
2. Place `_selftest()` function before `main()`
3. Use built-in `assert` statements; prefer `assert x == y, context_dict` for error messages
4. Validate with hardcoded inputs; avoid network calls
5. Print "selftest OK" on success; let AssertionError propagate on failure
6. No external dependencies; use only stdlib

**When testing data transformations:**
- Validate input and output shapes:
  ```python
  precos_antes = [100, 120, 150]
  precos_depois = filter_outliers(precos_antes)
  assert isinstance(precos_depois, list), f"Expected list, got {type(precos_depois)}"
  assert all(isinstance(v, (int, float)) for v in precos_depois), "All prices must be numeric"
  ```

**When testing API logic:**
- Mock responses as dicts:
  ```python
  response_mock = {"resultado": [{"precoUnitario": 100.0}], "paginasRestantes": 0}
  fontes = [r for r in response_mock.get("resultado")]
  assert len(fontes) == 1
  ```

---

*Testing analysis: 2026-07-06*
