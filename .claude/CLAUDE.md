<!-- GSD:project-start source:PROJECT.md -->

## Project

**DEV_Licita — Pesquisa de Preços 2.0 + Geração de Documentos**

Automação do ciclo de licitação pública do CMASM (UASG 744030, Marinha do Brasil) sob a Lei 14.133/2021: do pedido de material bruto até DFD/ETP/TR, planilha de processo, pesquisa de preços conforme IN SEGES 65/2021 e monitoramento de execução de ARP. Usuário único: oficial encarregado dos processos, que opera via skills do Claude, scripts Python e ferramentas HTML standalone.

Este milestone moderniza a pesquisa de preços (novas fontes oficiais + trilha de auditoria) e fecha o buraco de geração automatizada de documentos (DFD/ETP/TR).

**Core Value:** Pesquisa de preços por item, defensável perante auditoria (IN 65/2021), com o mínimo de trabalho manual — se todo o resto falhar, a mediana composta com fontes rastreáveis tem que estar certa.

### Constraints

- **Tech stack**: Python stdlib + openpyxl/requests/unidecode; HTML standalone sem servidor (CORS limita browser a PNCP/Anthropic); .docx via python-docx ou docx npm — ferramentas devem rodar offline/local
- **Legal**: IN SEGES 65/2021 — pesquisa por item, mín. 3 fontes (ou justificar), ≥1 governamental, outliers descartados com justificativa; Lei 14.133 arts. 18/23/40/41
- **Autenticação**: SERPRO Bearer ~10min capturado manualmente; Portal Transparência token gratuito server-side only; PNCP/dadosabertos sem token
- **Dados**: `tamanhoPagina` dadosabertos 10–500; quantidade PNCP em cotação sempre 1; nunca deletar fonte de preço (só desabilitar)
- **Idioma**: pt-BR em código, docs e interação
- **Formatação docs**: Calibri 12, preto, sem cores/formas em tabelas — texto será transposto ao compras.gov

<!-- GSD:project-end -->

<!-- GSD:stack-start source:codebase/STACK.md -->

## Technology Stack

## Languages

- Python 3 - Scripts for procurement process automation, price research, and ARP execution (`skills/*/scripts/*.py`)
- JavaScript/HTML5 - Browser-based tools for PNCP search and price research (`tools/*.html`)
- Bash - Build automation and CI/CD (`build.sh`)

## Runtime

- Python 3.x (no version pinned; stdlib-heavy design)
- Node.js ecosystem (frontend tooling via CDN only; no npm project)
- pip (Python)

## Frameworks

- openpyxl 0.18+ - Excel spreadsheet generation and manipulation (`skills/licitacao-publica/scripts/srp_main.py`)
- requests - HTTP library for API calls (`skills/licitacao-publica/scripts/srp_por_item.py`, `skills/analise-arp/scripts/`)
- urllib (stdlib) - HTTP requests without external dependencies (`skills/licitacao-publica/scripts/precos_abertos.py`, `skills/analise-arp/scripts/arp_abertos.py`)
- XLSX.js (CDN) v0.18.5 - Excel import/export in browser (`tools/srp_licitacao.html`)
- Fetch API (native) - HTTP client in browser tools
- gov.br Design System CSS (DSGOV) - Padrão Digital de Governo styling (`https://cdngovbr-ds.estaleiro.serpro.gov.br/design-system/`)

## Key Dependencies

- openpyxl - Required for all spreadsheet generation (PEDIDO and PROCESSO sheets with formulas)
- requests - Used for SERPRO API token-based price research (`srp_por_item.py`)
- unidecode - Unicode normalization for CATMAT lookups and item descriptions
- concurrent.futures (stdlib) - Thread pooling for parallel API calls (`srp_por_item.py`)
- json (stdlib) - JSON parsing for all API responses
- urllib.request/parse/error (stdlib) - HTTP and URL encoding (baseline for token-free scripts)
- statistics (stdlib) - Median calculation for price composition (`precos_abertos.py`)
- argparse (stdlib) - CLI argument parsing (all scripts)

## Configuration

- Manually captured SERPRO Bearer tokens (10 min expiry, decoded JWT)
- Anthropic API key optional (browser password field in `srp_licitacao.html`, NOT persisted)
- Compras.gov.br UASG/OM details hardcoded in Python config dicts (`CONFIG` in `srp_main.py`, CMASM default `744030`)
- `build.sh` - Packages each `skills/<name>/` as a `.skill` zip file (excludes `__pycache__`, `.pyc`)
- Output: `dist/*.skill` (gitignored)

## Platform Requirements

- Python 3.x with pip
- Bash shell
- Text editor (scripts are plain Python)
- Browser with JavaScript enabled (for HTML tools)
- **Execution environment:** Anthropic Claude Code / Claude Code SDK (skills deployed as `.skill` zips)
- **Browser tools:** Modern browser (Chrome, Edge, Firefox) with CORS support
- **API access:** Outbound HTTPS to government endpoints (PNCP, SERPRO, Dados Abertos, Portal da Transparência)

## Notes

- **No test suite:** Scripts run directly without pytest or unittest framework
- **No linter/formatter:** No eslint, prettier, black, or similar configured
- **No bundler:** HTML tools are single-file, self-contained; no Webpack/Vite/Esbuild
- **No module import system:** Python scripts use `sys.path.insert()` for local relative imports (`precos_abertos.py` loaded by `srp_main.py`)
- **No version constraints:** Dependencies installed without lock file; `openpyxl` and `unidecode` may drift over time
- **Token management:** SERPRO API Bearer tokens are ephemeral (10 min); scripts warn on expiry and checkpoint before reauth

<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->

## Conventions

## Naming Patterns

- Python scripts: `snake_case.py` (e.g., `srp_main.py`, `precos_abertos.py`, `arp_abertos.py`)
- HTML tools: `snake_case.html` (e.g., `srp_licitacao.html`, `pncp_price_lookup.html`)
- Documentation: `UPPERCASE.md` for specs (e.g., `SKILL.md`), lowercase for content (e.g., `pncp_pesquisa_metodologia.md`)
- Python: `snake_case()` for all functions (e.g., `coletar_precos()`, `compor_mediana()`, `estatisticas()`, `limparDesc()`)
- JavaScript: Mixed convention — `camelCase()` for most functions (e.g., `classificar()`, `handleDrop()`, `processXLSX()`), some snake_case like `limparDesc()` for inline consistency
- Utility/internal functions: Prefix with `_` for private (e.g., `_get()`, `_paginar()`, `_precos()`, `_f()`, `_item_key()`, `_selftest()`)
- HTTP request function: `req()` (generic API caller in `srp_main.py`)
- Acronyms: ALL_CAPS for config constants (e.g., `CATMAT_DB`, `PRECOS_REFERENCIA`, `BASE`, `CONFIG`)
- Global state objects: Capitalized (e.g., `G` in JavaScript for global state; `CATALOGO` dict for product catalog)
- Local variables: `snake_case` in Python (e.g., `entrada_norm`, `resultado`, `catmat`, `token_valido`)
- Local variables: `camelCase` in JavaScript (e.g., `sheetName`, `hIdx`, `tokenExp`, `rodando`)
- Abbreviated: `n_fontes`, `v_mercado`, `qtd_emb` (quantity per embedding unit), `vu` (valor unitário), `qemp` (quantidade empenhada)
- No explicit type hints in Python (stdlib-only codebase, no typing module)
- Dict keys: `snake_case` (e.g., `"entrada_original"`, `"tipo_entrada"`, `"qtd_empenhada"`)
- Tuple unpacking: Direct (e.g., `catmat, un, emb, qtd = (...)`)

## Code Style

- No automated formatter configured (no `.prettierrc` or `.eslintrc` files)
- Tab width: 4 spaces (Python implicit)
- JavaScript: Minified/compact in HTML `<script>` blocks (single-file tools)
- Line length: No strict limit, but `srp_main.py` averages ~100 chars per line
- No linter configured (no `.flake8`, `.pylintrc`, or similar)
- Imports organized at top of file: stdlib first, then third-party (openpyxl, requests), then local modules
- English and Portuguese mixed:
- Decorative separators: Horizontal lines with em-dashes (`# ─── CONFIGURAÇÃO ───`) mark major sections
- File headers: Module docstring at top with purpose and usage examples

## Import Organization

#!/usr/bin/env python3

- None configured in codebase
- Relative imports via sys.path for same-directory modules

## Error Handling

- Try-except blocks catch broad exceptions (stdlib only, no custom exceptions)
- Errors returned as dicts with `_err` and `_msg` keys (API response convention):
- Silent fallbacks common: `except Exception: pass` with `return None` fallback (e.g., in `extrair_preco_link()`)
- Token expiration checked explicitly: `token_valido()` returns seconds remaining; scripts warn before running dry
- API pagination: Break on error, print to stderr, continue with partial results

## Logging

## Comments

- Business logic: Always explain *why* (e.g., "outliers >3σ from median" with threshold rationale)
- Data transformations: Document input/output shape (e.g., "tuple (catmat, un, emb, qtd)")
- Regex patterns: Explain what's being matched (e.g., "1.234,56 → milhar '.' decimal ','")
- Hard-coded values: Justify why they exist (e.g., "30% acima do valor de mercado para teto TR")
- Python uses docstrings for functions:
- Docstring pattern: One-liner description in Portuguese, no type hints, no params documented separately
- JavaScript: No JSDoc comments observed; functions documented in module-level comments above or inline

## Function Design

- Keep ≤3 positional args; use dicts for config (e.g., `CONFIG` global dict in `srp_main.py`)
- Optional args: Use `None` as sentinel (e.g., `body=None, base=None, token=None`)
- Keyword-only: Not used (no Python 3.8+ style)
- Prefer dicts over tuples (dicts are self-documenting with keys)
- Multiple return types: Dict with error key (e.g., `{"_err": code}`) for API calls, or `None` for silent failures
- List of dicts for tabular data (e.g., `coletar()` returns list of item dicts)

## Module Design

- No `__all__` defined
- Private functions: Prefix with `_` (e.g., `_get()`, `_precos()`, `_selftest()`)
- Public functions at end of file, after config/constants
- None observed; each script is standalone executable

## Style Features Observed

- Brazilian format support: `_parse_preco_br()` handles both "1.234,56" (thousands.decimal) and JSON "1234.56"
- Price validation: Reject outliers (< 1.0 or > 1_000_000) early
- Unicode NFD normalization: `unicodedata.normalize("NFD", ...)`
- Accent stripping: Remove diacritics for matching
- Whitespace cleanup: `str.strip()` and regex-based word boundary fixes
- `CATALOGO`: Dict of product keywords → (CATMAT, unit, packaging, qty)
- `PRECOS_REFERENCIA`: Dict of product keywords → price estimate
- `CATMAT_DB`: List of (regex, catmat_code, grupo_name) tuples for pattern matching
- Column indexing by header lookup: `hdr.findIndex(h => h.startsWith('CATMAT'))`
- Dict representation with positional order (preserved in Python 3.7+)

<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->

## Architecture

## System Overview

```text

```

## Component Responsibilities

| Component | Responsibility | File |
|-----------|----------------|------|
| **Request Parser** | Read text/Excel/links, normalize quantity/descriptions | `skills/licitacao-publica/scripts/srp_main.py` |
| **Catalog Lookup** | Match input to CATMAT, unit, packaging, quantity | `srp_main.py` — `CATALOGO`, `PRECOS_REFERENCIA` dicts |
| **Price Extractor** | Extract price from product links (JSON-LD, WooCommerce API, regex) | `srp_main.py` — `extrair_preco_link()`, `_precos_de_html()` |
| **Packaging Optimizer** | Convert requested qty to commercial packaging (boxes, rolls, bobbins) | `srp_main.py` — `otimizar_embalagem()` |
| **Spreadsheet Builder** | Generate Excel with PEDIDO/PROCESSO tabs, formulas for qty/price calculations | `srp_main.py` — `gerar_planilha()` |
| **Token-Free Price Searcher** | Query Compras Dados Abertos for homologated prices, compose median to target | `skills/licitacao-publica/scripts/precos_abertos.py` |
| **SERPRO Price API** | PNCP API calls with Bearer token, source selection, median calculation | `srp_main.py` — `pesquisar_todos_itens()` |
| **ARP Execution Collector** | Join modulo-arp endpoints 2 (item data) + 4 (real commitments) for execution KPIs | `skills/analise-arp/scripts/arp_abertos.py` — `coletar()` |
| **HTML Tool UI** | Browser-based UI for SRP processing, PNCP search, token management | `tools/srp_licitacao.html`, `tools/pncp_price_lookup.html` |

## Pattern Overview

- Request-driven state: data flows through Python scripts via command-line, saved as Excel checkpoints
- Two-track API access: Python scripts use token-free Dados Abertos (richer, per-CATMAT); browser tools use PNCP public API (CORS-enabled)
- Local CATALOG dict drives product identification; keywords normalized via `norm()` (unidecode + lowercase)
- CATMAT is determined during price search, not pre-assigned — allows flexible source selection per item
- Spreadsheet is re-saved as checkpoint after every operation (price research, formula updates)
- No global state manager; each script is standalone with JSON resume files for long operations

## Layers

- Purpose: Accept request in any format (text, Excel, links, descriptions)
- Location: `skills/licitacao-publica/scripts/srp_main.py` — `ler_pedido_*()` functions
- Contains: Text file parser, Excel reader, link normalizer
- Depends on: openpyxl for Excel I/O
- Used by: Main pipeline
- Purpose: Identify products, assign CATMAT/unit, optimize commercial packaging
- Location: `srp_main.py` — `identificar_item()`, `otimizar_embalagem()`
- Contains: Local CATALOG dict (keywords → CATMAT/unit/packaging), price extraction from links
- Depends on: `CATALOGO`, `PRECOS_REFERENCIA` dicts, HTML parsing (JSON-LD, WooCommerce API, regex)
- Used by: Spreadsheet builder
- Purpose: Create Excel workbook with PEDIDO (input summary) + PROCESSO (procurement details) tabs
- Location: `srp_main.py` — `gerar_planilha()`, `atualizar_planilha()`
- Contains: openpyxl formatting, formula injection (qty optimization, price calculations)
- Depends on: Identified item data, packaging info
- Used by: Price research, final export
- Purpose: Fetch homologated prices from government sources, select sources, compose median
- Location: 
- Contains: Dados Abertos API calls, SERPRO API calls, source filtering logic
- Depends on: CATMAT, target price (v_mercado), state resume files
- Used by: Spreadsheet checkpoint updates
- Purpose: Track actual purchase commitments (empenhado), remaining balance (saldo), execution %
- Location: `skills/analise-arp/scripts/arp_abertos.py` — `coletar()`, KPI calculations
- Contains: Dados Abertos modulo-arp endpoints (item + commitment join), execution metrics
- Depends on: PNCP item data, real commitment data (empenhado/registrada)
- Used by: Execution tracking, ARP monitoring

## Data Flow

### Primary Request Path (Pre-Contract)

### Secondary Flow: Post-Homolog Execution (ARP)

### State Management

- `srp_state_*.json` — SERPRO price research resume (token expiry, completed items, next item)
- Saved after each item processed to allow resumption on token expiry
- Format: `{"token_exp": timestamp, "item_idx": int, "results": [...]}`
- After each major operation (packaging calc, price research), re-save Excel
- Allows manual inspection and incremental workflows

## Key Abstractions

- Purpose: Map normalized keywords (unidecode + lowercase) to CATMAT/unit/packaging
- Location: `srp_main.py:53–116` — ~200 entries (parafuso, fibra optica, switch, etc.)
- Pattern: `"keyword": (catmat_str, unit_str, packaging_desc, qty_per_package)`
- Used by: `identificar_item()`, `gerar_descricao_tecnica()`
- Purpose: Select 2–3 price sources near a target (v_mercado) to form stable median
- Location: `precos_abertos.py:100–150`
- Pattern: Filter by ratio (`target × 0.70` to `target × 1.50`), pick those closest to target
- Key insight: Median NOT of all sources, but of a curated subset — reflects the SERPRO UI manual workflow
- Purpose: Calculate derived columns (TETO+30%, TETO+50%, Δ%) automatically
- Location: Injected during `gerar_planilha()` and updated during price research
- Pattern: Cell references use `=` prefix; decimal/currency formatting applied
- Browser tools (HTML/JS) → Call PNCP API directly (CORS: `access-control-allow-origin: *`)
- Python scripts → Call Dados Abertos (no CORS, but richer — per-CATMAT, real commitments)
- Reason: Python can make arbitrary requests; browser sandbox blocks cross-origin without CORS

## Entry Points

- Location: `skills/licitacao-publica/scripts/srp_main.py`
- Invocation: `python srp_main.py pedido.txt [--abertos|--cotacao N --token "Bearer..."] [--precos-link]`
- Triggers: Text/Excel file with request list
- Responsibilities:
- Location: `skills/licitacao-publica/scripts/precos_abertos.py`
- Invocation: `python precos_abertos.py --catmat 467549 --alvo 585 --estado RJ`
- Triggers: Single-CATMAT price research (no request parsing)
- Responsibilities: Fetch homologated prices, compose median, output stats
- Location: `skills/analise-arp/scripts/arp_abertos.py`
- Invocation: `python arp_abertos.py --uasg 744030 --ano 2024 --json execucao.json`
- Triggers: UASG + year
- Responsibilities: Collect homologated items, fetch real commitments, calculate KPIs, export JSON
- Location: `tools/srp_licitacao.html`
- Entry: Open in browser, paste XLSX or item list, enter SERPRO token (optional, BYO)
- Triggers: User manual action
- Responsibilities:
- Location: `tools/pncp_price_lookup.html` / `pncp_carona_finder.html`
- Entry: Open in browser, enter object keyword, modality code
- Triggers: User manual search
- Responsibilities: Query PNCP API, display results, allow selection

## Architectural Constraints

- **Threading:** Single-threaded. CLI scripts execute sequentially; browser tools are single JS thread (no Web Workers used).
- **Global state:** `CATALOGO` and `PRECOS_REFERENCIA` dicts are module-level constants in `srp_main.py` (not mutable). Price research state (token, item index) stored in JSON files (`srp_state_*.json`), not in memory.
- **Circular imports:** None detected; scripts import `precos_abertos` module from same directory but no circular dependency.
- **External API dependency:** SERPRO token expires in ~10 min; script polls JWT `exp` field and warns before expiry. Datos Abertos is token-free and stable.
- **Spreadsheet as source of truth:** Excel file is the primary artifact; price research results written back as columns (MED.PNCP, Δ%, V.UNIT.TR). No database; `output/` is filesystem-based.
- **Packaging boundary:** QTD_OTM calculated by rounding up to nearest package size; if no match in CATALOG, defaults to qty=1 (no packaging).
- **CATMAT determinism:** Same keyword matched in CATALOG always returns same CATMAT; if keyword not in CATALOG, defaults to generic 322027 (eletrônicos).

## Anti-Patterns

### Generic CATMAT for All Items

### Reusing One Price Source for Multiple Items

### Deleting a Price Source Instead of Disabling

### Treating TR Description = Search Description

## Error Handling

- Network timeouts: Retry up to 3×, then skip item with warning message to stderr
- Price extraction failure: Log reason (JSON-LD not found, regex no match), default to `None`, proceed without price
- EXCEL write-protect: Detect openpyxl `PermissionError`, suggest closing file in GUI, exit cleanly
- SERPRO token expiry: Decode JWT `exp`, warn before timeout, save state file for resumption
- PNCP HTTP 400/500: Log error detail, skip that cotacao/item, continue with next
- Packaging boundary (no match): Default to qty=1 (no optimization), flag in OBS column

## Cross-Cutting Concerns

<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->

## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, `.github/skills/`, or `.codex/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->

## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:

- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->

## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
