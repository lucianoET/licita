# Codebase Concerns

**Analysis Date:** 2026-07-06

## No Test Suite

**Impact:** HIGH — Critical business logic untested

**What's missing:**
- Zero automated tests across 13 Python/JS/HTML files
- Only 6 basic assertions in `srp_main.py` via `--selftest` flag (price parsing only)
- Complex price composition logic in `precos_abertos.py` (lines 93–125) not covered
- API integration in `srp_licitacao.html` (lines 733–788) not validated
- Consolidation logic in `srp_main.py` (lines 653–660) unchecked

**Fragile areas without coverage:**
- `_precos_de_html()` (line 281): Multiple regex patterns, no verification that all sites handled
- `compor_mediana()` (line 93): Combination logic could fail silently if all prices are outliers
- `processarItem()` in HTML (line 880): Multi-step API orchestration with manual retry logic
- Token expiry detection (JWT decode without signature verification, line 172)

**Fix approach:** Add pytest suite with fixtures for:
1. Price extraction from sample HTML (WooCommerce, JSON-LD, microdata, plain text)
2. Median composition edge cases (single price, all outliers, empty pool)
3. CATMAT consolidation (duplicate detection, model extraction)
4. API response parsing (errors, pagination, missing fields)

**Estimate:** 20–30 test cases minimum for regression safety.

---

## Input Validation & Sanitization

**Impact:** MEDIUM — Data corruption, API errors

**What's missing:**
- `identificar_item()` (line 349): No validation on entrada; accepts URLs, free text, model codes without checks
- `otimizar_embalagem()` (line 586): No validation that `qtd_sol` is positive integer
- HTML tool (line 710): Direct assignment `G.itens[idx].qtd=+this.value` without bounds check
- `processar()` in HTML: Overhead input (line 184) allows 0–100 but never clamped server-side
- CATMAT input: Accepts any string, converted with `.replace(/\D/g, '')` (line 774) which silently corrupts

**Specific failures:**
- `qtd_otm` can become 0 if `qtd_sol < qtd_emb` (line 609, `ceil(1/305)=1` but design assumes qtd_emb ≥ 1)
- Negative overhead not rejected; could produce negative teto
- CATMAT "ABC" becomes "000000" after regex (line 774)
- User enters "12A34" for CATMAT → becomes "1234" (4 digits, invalid per IN SEGES)

**Fix approach:**
- `srp_main.py`: Add validation function before `processar_pedido()`
- HTML tool: Validate input on change, show error state
- Accept only: `qtd_sol` (int >0), `overhead` (0–100), `catmat` (6-digit string or "---")

**Example fix location:** `srp_main.py` line 630–640 before processing loop

---

## API Key & Token Exposed in Browser

**Impact:** CRITICAL — Security breach risk

**What's missing:**
- Claude API key stored in JS global `G.apiKey` (line 760, srp_licitacao.html)
- Token stored in plain global `G.token` (line 841)
- No session storage, no httpOnly cookies — keys visible to JavaScript console and DevTools
- Browser-side API calls leak both Bearer token and Anthropic key in request headers
- User pastes key into text input (line 132, 809) — logged in browser history

**Exposure vectors:**
1. Browser console: `console.log(G.apiKey)` reveals key
2. Network inspector: Raw Authorization headers visible
3. Browser history: Token paste field
4. Page source: Hardcoded model name "claude-sonnet-4-20250514" (line 759) is public but API key is not

**Fix approach:**
1. Move token/API key input to server-side proxy only
2. If browser-side: Use sessionStorage (cleared on close) + require re-auth per session
3. Proxy all API calls through backend to strip credentials
4. Add CSP headers to block external API access
5. Use short-lived tokens (current tool allows arbitrary bearer tokens)

**Severity:** Keys could be compromised via:
- User sharing screen/recording
- GitHub accidental commit (if code ever checked in)
- Browser extension reading page JS

---

## Fragile Web Scraping (HTML Price Extraction)

**Impact:** MEDIUM — Wrong prices → oversized tetos

**What's missing:**
- `_precos_de_html()` (line 281): 4 separate extraction methods (JSON-LD, microdata, meta tags, blobs)
- Falls through methods with no logging of which worked or why previous failed
- WooCommerce pattern match `'/produtos?/([^/?#]+)'` (line 303) brittle — fails if URL structure changes
- `_fetch_txt()` (line 259): 12s timeout fixed; some sites load JS → no price found
- Cache is global `_PRECO_CACHE` (line 255), never expires
- Outlier filtering: `1 < val < 1_000_000` (line 237) arbitrary bounds — accepts any price

**Specific failures:**
```
Example: ML.com product loaded via JavaScript
  HTML returned: no price visible
  Result: extrair_preco_link() returns None
  Fallback: Uses PRECOS_REFERENCIA["camera ip"] = 450.00 (hardcoded, stale)
```

**Risk:**
- If site changes structure (e.g., moves to JSON API), extraction breaks silently
- Price parsing handles "R$ 1.234,56" and "1234.56" but not "1.234.56" (dot as thousands separator without comma)
- WooCommerce API endpoint `wp-json/wc/store/products?slug=X` may return empty list if product not found (no error)

**Fix approach:**
1. Add logging: "Tried JSON-LD: found N prices | Tried microdata: found N prices | Tried WooCommerce: found price"
2. Use stdlib `html.parser` instead of regex for structured data
3. Add site-specific handlers for known retailers (ML, Amazon BR, B2Brazil) instead of generic
4. Cache with TTL (e.g., 24h max)
5. Fall back to user-input price if extraction fails, don't silently use reference price

**Current code location:** `srp_main.py` lines 259–347

---

## Hardcoded CATMAT Mappings (Brittle, Duplicates)

**Impact:** MEDIUM — Loss of specificity, wrong items consolidated

**What's missing:**
- `CATALOGO` dict (line 53): Maps keywords to (catmat, un, embalagem, qtd)
- Multiple items map to same CATMAT: "camera ip", "camera dome", "camera bullet", "camera ptz" → many → "322027"
- Pattern matching: "camera" matches both "camera ip" (fixed) and "camera ptz" (pan/tilt/zoom, 14x price difference)
- Consolidation key (line 649): `catmat + "_" + model` — if model not detected, items with same catmat merge incorrectly

**Examples of problems:**
```
User input: "2 | camera ip hikvision 5mp" + "1 | camera ptz 20x zoom"
  Both map to CATMAT 322027
  Model extraction finds "ip" and "ptz" → different keys, no merge ✓
  But if model not explicit:
    "2 | camera" + "1 | câmera" (typo)
    Both → CATMAT 322027, no model detected
    Consolidation key = "322027_camera"
    Result: 3 items merged, mediana for mid-range IP price used for expensive PTZ ✗
```

**Fix approach:**
1. Move CATMAT to JSON with metadata: `{catmat, keywords: [], priority: 0, notes: ""}`
2. Add priority ordering (longer keywords first) to avoid "camera" matching before "camera ptz"
3. Add `_min_price`, `_max_price` bounds per catmat — warn if merged items differ by >50%
4. Create separate catmat for high-variance categories (e.g., "camera_ptz": "322028")

**Current code:** `srp_main.py` lines 53–116, consolidation at lines 643–660

---

## API Pagination Hardcoded (Silent Data Loss)

**Impact:** MEDIUM — Incomplete price research

**What's missing:**
- `coletar_precos()` (line 46, precos_abertos.py): `max_paginas=5` hardcoded
- Loop breaks when `paginasRestantes <= 0` but silently stops at page 5 if more exist
- No warning logged if page 5 is reached with `paginasRestantes > 0`
- `pesquisar_precos_item()` (line 918, srp_main.py): Also loops 5 pages hardcoded

**Failure scenario:**
```
CATMAT 322027 (camera/eletrônico genérico): 500+ homologated items
  Pages 1–5: 100 items collected
  Pages 6–10: Data discarded
  Result: Median biased toward page 1 (lowest prices often listed first)
```

**Fix approach:**
1. Fetch page count first, loop until complete or hit a safety limit (e.g., 100 pages = 10,000 items)
2. Log: "Collected N items across M pages"
3. Add CLI flag: `--max-fontes 1000` to cap collection
4. For small CATMATs, warning if page 2 is reached (indicates pool is small, possible inflation)

**Locations:** `precos_abertos.py` line 46, `srp_main.py` line 918

---

## No Rate Limiting / Backoff

**Impact:** MEDIUM — API blocks, lost requests

**What's missing:**
- `pesquisar_precos_item()` (line 897): Fires 3+ sequential API calls per item with `time.sleep(0.3)` between items
- HTML tool (line 880): `processarItem()` fires 3 SERPRO calls per item in tight loop
- 30 items × 3 calls = 90 calls/iteration; 10 iterations = 900 calls in minutes
- No jitter, no exponential backoff on HTTP 429 (rate limit)
- Browser-side processing (HTML tool) could fire unlimited parallel requests

**Failure:**
```
SERPRO API: 100 req/min soft limit
  Items 1–20: OK (60 calls, <1 min)
  Item 21: HTTP 429 "Too Many Requests"
  Handling: Returns {"_err": "429"} → logged as warning, item marked "erro_api"
  No retry, no backoff
```

**Fix approach:**
1. Add exponential backoff (base 2s, max 30s) on HTTP 429
2. Add jitter: `sleep(random.uniform(0.5, 1.5) * iteration)`
3. Implement request queue with rate limiting (e.g., httpx with limits)
4. Log: "Rate limited at item N, pausing 30s"

**Current code:** `req()` function (line 178, srp_main.py), `apiFetch()` (line 838, HTML)

---

## No Persistent State / Database

**Impact:** MEDIUM — Data loss on crash, no resumability

**What's missing:**
- `pesquisar_todos_itens()` (line 1000): All state in memory `processados` list
- If script crashes mid-way, all price data lost
- Spreadsheet saved after each item (checkpoint design), but SERPRO API metadata not saved
- HTML tool (line 880): No state file — if browser closes, all PNCP results lost
- `srp_por_item.py` (line 20): Attempts to use JSON state file `STATE = "/home/claude/srp_state_1192104.json"` but path hardcoded, never read in visible code

**Example:**
```
srp_main.py processing 30 items
  Items 1–15: PNCP data saved to spreadsheet
  Item 16: SERPRO timeout, retry loop fails
  Script exit(1)
  User restarts: Must start over, no memory of items 1–15
```

**Fix approach:**
1. Save state to JSON after each successful item: `{item_num, catmat, mediana, n_fontes, timestamp}`
2. On startup, load state and skip completed items
3. HTML tool: localStorage for state, persist to server if available
4. srp_por_item.py: Actually implement state file resume (code references STATE but never used)

**Current code:** `srp_main.py` lines 1000–1061 (checkpoint via gerar_planilha only)

---

## Spreadsheet Formula Brittleness

**Impact:** LOW — Formulas break if rows shift

**What's missing:**
- `geren_planilha()` (line 719): openpyxl formulas hardcoded to rows
  - Line 819: `=IF(L{row}>0,(L{row}/I{row})-1,"")` assumes column L is mediana, I is vmerc
  - Line 822: `=IF(L{row}>0,L{row},J{row})` assumes J is teto
  - If columns added/removed, formulas silently break

**Risk:** If someone rearranges columns (e.g., add CV column after UN), formulas reference wrong cells

**Fix approach:**
1. Use named ranges instead of cell references
2. Generate formulas dynamically from column layout dict
3. Validate column count matches expected

**Current code:** `srp_main.py` lines 767–823

---

## Large, Monolithic Files

**Impact:** LOW — Maintenance burden, hard to test/reuse

**What's missing:**
- `srp_main.py`: 1272 lines (identification, optimization, spreadsheet, API, price research all mixed)
- `srp_licitacao.html`: 1320 lines (UI, API calls, data processing, export logic)
- No separation of concerns: parser, processor, API client, spreadsheet generator all in one file

**Fix approach:**
1. Extract modules: `srp_parser.py`, `srp_processor.py`, `srp_api.py`, `srp_xlsx.py`
2. HTML: Extract `srp-api.js`, `srp-ui.js`, `srp-export.js`
3. This enables unit testing individual pieces

---

## Division by Zero Risk

**Impact:** LOW — Rare but crashes

**What's missing:**
- `simplificar_similares()` (line 150, precos_abertos.py):
  ```python
  perto = grupo and (i["alvo"] - grupo[0]["alvo"]) / grupo[0]["alvo"] * 100 <= tol_pct
  ```
  If `grupo[0]["alvo"]` is 0, division by zero raises ZeroDivisionError

**Fix approach:**
1. Add guard: `if grupo and grupo[0]["alvo"] > 0:`

**Current code:** `precos_abertos.py` line 150

---

## Outlier Filtering Can Silently Use All Prices

**Impact:** LOW — Bad statistics but continues

**What's missing:**
- `estatisticas()` (line 76, precos_abertos.py):
  ```python
  validos = [v for v in precos if bruta / margem_outlier <= v <= bruta * margem_outlier] or precos
  ```
  If no prices pass filter, uses all prices without warning
  Same in `compor_mediana()` (line 107): "Se 0 ou 1 na faixa → usa todos"

**Risk:** Silent fallback can inflate median if dataset has systematic bias

**Fix approach:**
1. Log when outlier removal disabled: `"All prices are outliers (CV > 3.0), using all {n} prices"`
2. If CV > 1.5 after outlier removal, add warning flag to item

**Current code:** `precos_abertos.py` lines 82, 107

---

## Token JWT Validation Weak

**Impact:** MEDIUM — Could use expired token past exp claim

**What's missing:**
- `decode_jwt()` (line 163, srp_main.py): Decodes without verifying signature
- `token_valido()` (line 172): Checks `exp` claim but doesn't verify HMAC
- An attacker could modify `exp` in JWT and script would accept it
- HTML tool (line 1225): Same weak decode

**Fix approach:**
1. Document that tokens must be validated by SERPRO before use (server-side validation)
2. Add note: "JWT decode is for informational purposes only; server validates"
3. Consider using a JWT library with signature verification

**Current code:** `srp_main.py` lines 163–176, HTML lines 1221–1228

---

## Missing Critical Features / Gaps

**[Feature gap]:**
Problem: No price monitoring/trend analysis (just median of last 12 months)
Blocks: Can't identify if a CATMAT is becoming more expensive
Priority: LOW

---

**[Feature gap]:**
Problem: No approval workflow (anyone can change CATMAT/teto in HTML tool)
Blocks: Compliance audit trail missing
Priority: MEDIUM

---

**[Feature gap]:**
Problem: No integration with Contratos.gov.br (ARP execution data separate, manual)
Blocks: Can't auto-correlate requested vs. purchased prices
Priority: MEDIUM

---

## Security: API Key in Code

**Impact:** CRITICAL if committed

**What's missing:**
- HTML tool hardcodes Anthropic model ID (line 759: `claude-sonnet-4-20250514`) — not secret
- But allows user to paste any API key into password field (line 809) → risk if code ever version-controlled
- No `.gitignore` entry for keys in browser localStorage

**Fix approach:**
1. Add note to CLAUDE.md: "Never commit .env or HTML files with default API keys"
2. Use environment variables for model name (allow override)
3. If HTML must support API keys, use sessionStorage only (cleared on close)

---

## Compliance & Audit Trail

**Impact:** MEDIUM — Licitação Lei 14.133 requires documentation

**What's missing:**
- No log file of price research decisions (which sources enabled/disabled, why)
- PNCP mediana and sources not persisted in audit trail
- Spreadsheet metadata: date, user, token used (if any) not tracked
- Can't trace back why a specific mediana was chosen (which sources, which method)

**Fix approach:**
1. Add audit log JSON per cotação: timestamp, user, item, method, sources, mediana, CV, decision
2. Export audit log alongside XLSX
3. Encrypt if containing token info

**Current code:** Missing entirely; would go in `srp_main.py` after `pesquisar_todos_itens()`

---

## Test Coverage Gaps (Beyond missing suite)

**[Untested area]:**
What's not tested: Price consolidation edge cases
  - All prices identical (mediana = price)
  - Only 1 price available
  - All prices outliers (CV > 3)
  - Price of 0.01 vs 1_000_000
Files: `precos_abertos.py` lines 93–125
Risk: Wrong median calculation could inflate teto by 50%+ undetected
Priority: HIGH

---

**[Untested area]:**
What's not tested: CATMAT consolidation across similar items
  - "parafuso m6" + "parafuso m8" → separate or merge?
  - Current logic: Only merge if model extracted and identical
  - Risk: User enters two items with same CATMAT but different spec → 2x quantity in spreadsheet
Files: `srp_main.py` lines 643–660
Risk: Over-order material
Priority: MEDIUM

---

## Performance Bottlenecks

**[Slow operation]:**
Problem: HTML price extraction (`extrair_preco_link()`) fetches full HTML per URL, parses 4 times
Files: `srp_main.py` lines 318–347
Cause: No caching of HTML, no parallel requests, 12s timeout per URL
Improvement path: Parallel fetches (ThreadPoolExecutor), cache HTML for 24h
Priority: LOW (only triggered with `--precos-link` flag, affects ~10 items typically)

---

## Known Issues Not Yet Fixed

**[Known issue]:**
Symptoms: WooCommerce API regex `'/produtos?/([^/?#]+)'` fails if URL is `/product/` not `/produtos/`
Files: `srp_main.py` line 303
Trigger: European Portuguese site (unlikely for BR focus)
Workaround: Hardcode price in PRECOS_REFERENCIA

---

---

*Concerns audit: 2026-07-06*
