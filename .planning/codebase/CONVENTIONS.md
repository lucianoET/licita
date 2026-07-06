# Coding Conventions

**Analysis Date:** 2026-07-06

## Naming Patterns

**Files:**
- Python scripts: `snake_case.py` (e.g., `srp_main.py`, `precos_abertos.py`, `arp_abertos.py`)
- HTML tools: `snake_case.html` (e.g., `srp_licitacao.html`, `pncp_price_lookup.html`)
- Documentation: `UPPERCASE.md` for specs (e.g., `SKILL.md`), lowercase for content (e.g., `pncp_pesquisa_metodologia.md`)

**Functions:**
- Python: `snake_case()` for all functions (e.g., `coletar_precos()`, `compor_mediana()`, `estatisticas()`, `limparDesc()`)
- JavaScript: Mixed convention — `camelCase()` for most functions (e.g., `classificar()`, `handleDrop()`, `processXLSX()`), some snake_case like `limparDesc()` for inline consistency
- Utility/internal functions: Prefix with `_` for private (e.g., `_get()`, `_paginar()`, `_precos()`, `_f()`, `_item_key()`, `_selftest()`)
- HTTP request function: `req()` (generic API caller in `srp_main.py`)

**Variables:**
- Acronyms: ALL_CAPS for config constants (e.g., `CATMAT_DB`, `PRECOS_REFERENCIA`, `BASE`, `CONFIG`)
- Global state objects: Capitalized (e.g., `G` in JavaScript for global state; `CATALOGO` dict for product catalog)
- Local variables: `snake_case` in Python (e.g., `entrada_norm`, `resultado`, `catmat`, `token_valido`)
- Local variables: `camelCase` in JavaScript (e.g., `sheetName`, `hIdx`, `tokenExp`, `rodando`)
- Abbreviated: `n_fontes`, `v_mercado`, `qtd_emb` (quantity per embedding unit), `vu` (valor unitário), `qemp` (quantidade empenhada)

**Types/Dicts:**
- No explicit type hints in Python (stdlib-only codebase, no typing module)
- Dict keys: `snake_case` (e.g., `"entrada_original"`, `"tipo_entrada"`, `"qtd_empenhada"`)
- Tuple unpacking: Direct (e.g., `catmat, un, emb, qtd = (...)`)

## Code Style

**Formatting:**
- No automated formatter configured (no `.prettierrc` or `.eslintrc` files)
- Tab width: 4 spaces (Python implicit)
- JavaScript: Minified/compact in HTML `<script>` blocks (single-file tools)
- Line length: No strict limit, but `srp_main.py` averages ~100 chars per line

**Linting:**
- No linter configured (no `.flake8`, `.pylintrc`, or similar)
- Imports organized at top of file: stdlib first, then third-party (openpyxl, requests), then local modules

**Comments:**
- English and Portuguese mixed:
  - Code structure: Portuguese comments (`# ─────────────────────────────────────────`)
  - Docstrings: Portuguese (e.g., `"""Normaliza string: lowercase, sem acento..."""`)
  - Inline comments: Portuguese for business logic, English for technical details
- Decorative separators: Horizontal lines with em-dashes (`# ─── CONFIGURAÇÃO ───`) mark major sections
- File headers: Module docstring at top with purpose and usage examples

## Import Organization

**Order (Python):**
1. Shebang (`#!/usr/bin/env python3`)
2. Module docstring
3. Standard library (urllib, json, re, sys, etc.)
4. Third-party (openpyxl, requests)
5. Local modules (relative imports via `sys.path.insert(0, ...)`)

**Example from `srp_main.py`:**
```python
#!/usr/bin/env python3
"""SRP Licitação — Script de Automação..."""

import os, sys, re, json, time, base64, datetime, argparse, unicodedata
import urllib.request, urllib.parse, urllib.error
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa

try:
    from openpyxl import Workbook, load_workbook
    # ...
except ImportError:
    print("Instale: pip install openpyxl"); sys.exit(1)
```

**Path Aliases:**
- None configured in codebase
- Relative imports via sys.path for same-directory modules

## Error Handling

**Patterns:**
- Try-except blocks catch broad exceptions (stdlib only, no custom exceptions)
- Errors returned as dicts with `_err` and `_msg` keys (API response convention):
  ```python
  except urllib.error.HTTPError as e:
      return {"_err": e.code, "_msg": e.read().decode()[:300]}
  except Exception as e:
      return {"_err": str(e)}
  ```
- Silent fallbacks common: `except Exception: pass` with `return None` fallback (e.g., in `extrair_preco_link()`)
- Token expiration checked explicitly: `token_valido()` returns seconds remaining; scripts warn before running dry
- API pagination: Break on error, print to stderr, continue with partial results

**No custom exceptions:** Use built-in `ValueError`, `TypeError`, basic assert statements in selftests

## Logging

**Framework:** `print()` with timestamp prefix (no logging module)

**Pattern:**
```python
def log(msg, level="INFO"):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] [{level}] {msg}")
```

**Levels observed:** INFO, WARN, ERROR (uppercase in brackets)

**Output:** stdout for normal logs, stderr for errors (`print(..., file=sys.stderr)`)

## Comments

**When to Comment:**
- Business logic: Always explain *why* (e.g., "outliers >3σ from median" with threshold rationale)
- Data transformations: Document input/output shape (e.g., "tuple (catmat, un, emb, qtd)")
- Regex patterns: Explain what's being matched (e.g., "1.234,56 → milhar '.' decimal ','")
- Hard-coded values: Justify why they exist (e.g., "30% acima do valor de mercado para teto TR")

**JSDoc/TSDoc:**
- Python uses docstrings for functions:
  ```python
  def norm(s):
      """Normaliza string: lowercase, sem acento, sem caracteres especiais."""
  ```
- Docstring pattern: One-liner description in Portuguese, no type hints, no params documented separately
- JavaScript: No JSDoc comments observed; functions documented in module-level comments above or inline

## Function Design

**Size:** Prefer small functions (<50 lines typical), accept larger when consolidating related logic

**Parameters:**
- Keep ≤3 positional args; use dicts for config (e.g., `CONFIG` global dict in `srp_main.py`)
- Optional args: Use `None` as sentinel (e.g., `body=None, base=None, token=None`)
- Keyword-only: Not used (no Python 3.8+ style)

**Return Values:**
- Prefer dicts over tuples (dicts are self-documenting with keys)
- Multiple return types: Dict with error key (e.g., `{"_err": code}`) for API calls, or `None` for silent failures
- List of dicts for tabular data (e.g., `coletar()` returns list of item dicts)

## Module Design

**Exports:**
- No `__all__` defined
- Private functions: Prefix with `_` (e.g., `_get()`, `_precos()`, `_selftest()`)
- Public functions at end of file, after config/constants

**Barrel Files:**
- None observed; each script is standalone executable

**Structure pattern (typical script):**
1. Shebang + docstring
2. Imports
3. Global CONFIG dicts
4. Utility functions (`def log()`, `def norm()`, `def _get()`)
5. Core business logic functions (`def coletar()`, `def compor_mediana()`)
6. Main entry point (`def main()` or `if __name__ == "__main__":`)

## Style Features Observed

**Numeric Format Handling:**
- Brazilian format support: `_parse_preco_br()` handles both "1.234,56" (thousands.decimal) and JSON "1234.56"
- Price validation: Reject outliers (< 1.0 or > 1_000_000) early

**String Normalization:**
- Unicode NFD normalization: `unicodedata.normalize("NFD", ...)`
- Accent stripping: Remove diacritics for matching
- Whitespace cleanup: `str.strip()` and regex-based word boundary fixes

**Constants as Lookup Tables:**
- `CATALOGO`: Dict of product keywords → (CATMAT, unit, packaging, qty)
- `PRECOS_REFERENCIA`: Dict of product keywords → price estimate
- `CATMAT_DB`: List of (regex, catmat_code, grupo_name) tuples for pattern matching

**Grid/Table Data:**
- Column indexing by header lookup: `hdr.findIndex(h => h.startsWith('CATMAT'))`
- Dict representation with positional order (preserved in Python 3.7+)

---

*Convention analysis: 2026-07-06*
