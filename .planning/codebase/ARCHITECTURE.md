<!-- refreshed: 2026-07-06 -->
# Architecture

**Analysis Date:** 2026-07-06

## System Overview

```text
┌─────────────────────────────────────────────────────────────────┐
│                    REQUEST INPUT LAYER                          │
│   Text | Excel | Links | Descriptions                           │
└──────────────────────┬──────────────────────────────────────────┘
                       │
         ┌─────────────┴─────────────┐
         │                           │
    ┌────▼────────────┐     ┌────────▼─────────┐
    │ CLI Scripts     │     │ Browser Tools    │
    │ (Python)        │     │ (HTML/JS/XLSX)   │
    └────┬────────────┘     └────────┬─────────┘
         │                           │
    ┌────▼──────────────────────────▼──────┐
    │   IDENTIFICATION & PACKAGING LAYER   │
    │  - CATALOG lookup (CATMAT/UN/EMB)   │
    │  - Price extraction (JSON-LD/regex) │
    │  - Quantity optimization            │
    │  `srp_main.py` • identificar_item() │
    └────┬─────────────────────────────────┘
         │
    ┌────▼─────────────────────────┐
    │  SPREADSHEET GENERATION       │
    │  (openpyxl, 2 sheets)         │
    │  • PEDIDO tab                 │
    │  • PROCESSO tab (formulas)    │
    │  `gerar_planilha()`           │
    └────┬────────────────────────┬─┘
         │                        │
    ┌────▼────────────┐  ┌───────▼─────────┐
    │ Token-Free Path │  │ Token-Auth Path │
    │ (Dados Abertos) │  │ (SERPRO API)    │
    └────┬────────────┘  └───────┬─────────┘
         │                       │
    ┌────▼────────────────────────▼──────┐
    │      PRICE COMPOSITION LAYER        │
    │  - Fetch homologated prices         │
    │  - Select 2-3 sources near target   │
    │  - Compose median to v_mercado      │
    │  • `precos_abertos.py`              │
    │  • SERPRO pesquisa-precos-backend   │
    └────┬─────────────────────────────────┘
         │
    ┌────▼──────────────────────────────┐
    │   SPREADSHEET CHECKPOINT          │
    │   (re-saved after each item)      │
    │   → output/processo_*.xlsx        │
    └──────────────────────────────────┘

          HOMOLOGATION (external PNCP)
                      │
         ┌────────────┴────────────┐
         │                         │
    ┌────▼───────────────┐  ┌──────▼────────────┐
    │   POST-HOMOLOG     │  │   ARP EXECUTION   │
    │  (analise-arp)     │  │   MONITORING      │
    └────┬───────────────┘  └──────┬────────────┘
         │                        │
         ├─ PNCP → item data ─────┤
         ├─ Contratos.gov.br ─────┤
         ├─ Dados Abertos join ───┤
         │                        │
    ┌────▼────────────────────────▼──────┐
    │      EXECUTION KPI LAYER            │
    │  - Homologated qty/value            │
    │  - Empenhado (committed) qty/value  │
    │  - Saldo (remaining balance)        │
    │  - % execution (financeiro/físico)  │
    │  `arp_abertos.py` • coletar()       │
    └─────────────────────────────────────┘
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

**Overall:** Skill-based pipeline with staged reference documents + CLI/browser tools.

**Key Characteristics:**
- Request-driven state: data flows through Python scripts via command-line, saved as Excel checkpoints
- Two-track API access: Python scripts use token-free Dados Abertos (richer, per-CATMAT); browser tools use PNCP public API (CORS-enabled)
- Local CATALOG dict drives product identification; keywords normalized via `norm()` (unidecode + lowercase)
- CATMAT is determined during price search, not pre-assigned — allows flexible source selection per item
- Spreadsheet is re-saved as checkpoint after every operation (price research, formula updates)
- No global state manager; each script is standalone with JSON resume files for long operations

## Layers

**Input Layer:**
- Purpose: Accept request in any format (text, Excel, links, descriptions)
- Location: `skills/licitacao-publica/scripts/srp_main.py` — `ler_pedido_*()` functions
- Contains: Text file parser, Excel reader, link normalizer
- Depends on: openpyxl for Excel I/O
- Used by: Main pipeline

**Identification & Packaging Layer:**
- Purpose: Identify products, assign CATMAT/unit, optimize commercial packaging
- Location: `srp_main.py` — `identificar_item()`, `otimizar_embalagem()`
- Contains: Local CATALOG dict (keywords → CATMAT/unit/packaging), price extraction from links
- Depends on: `CATALOGO`, `PRECOS_REFERENCIA` dicts, HTML parsing (JSON-LD, WooCommerce API, regex)
- Used by: Spreadsheet builder

**Spreadsheet Generation Layer:**
- Purpose: Create Excel workbook with PEDIDO (input summary) + PROCESSO (procurement details) tabs
- Location: `srp_main.py` — `gerar_planilha()`, `atualizar_planilha()`
- Contains: openpyxl formatting, formula injection (qty optimization, price calculations)
- Depends on: Identified item data, packaging info
- Used by: Price research, final export

**Price Research Layer:**
- Purpose: Fetch homologated prices from government sources, select sources, compose median
- Location: 
  - Token-free: `skills/licitacao-publica/scripts/precos_abertos.py` — `coletar_precos()`, `compor_mediana()`
  - Token-based: `srp_main.py` — `pesquisar_todos_itens()`, API calls via urllib
- Contains: Dados Abertos API calls, SERPRO API calls, source filtering logic
- Depends on: CATMAT, target price (v_mercado), state resume files
- Used by: Spreadsheet checkpoint updates

**Execution Monitoring Layer (Post-Homolog):**
- Purpose: Track actual purchase commitments (empenhado), remaining balance (saldo), execution %
- Location: `skills/analise-arp/scripts/arp_abertos.py` — `coletar()`, KPI calculations
- Contains: Dados Abertos modulo-arp endpoints (item + commitment join), execution metrics
- Depends on: PNCP item data, real commitment data (empenhado/registrada)
- Used by: Execution tracking, ARP monitoring

## Data Flow

### Primary Request Path (Pre-Contract)

1. Read request (`ler_pedido_*()`) — `srp_main.py:520–580`
   - Text: `ler_pedido_txt()` — parse `qty | description` or raw lines
   - Excel: `ler_pedido_xlsx()` — read columns QTD, ENTRADA
   - Output: list of `{"qtd_sol": int, "entrada": str}`

2. Identify item (`identificar_item()`) — `srp_main.py:349–450`
   - Match description/model/link to CATALOG keywords
   - Extract price from HTML (JSON-LD, WooCommerce `/wp-json/wc/store/products`, regex `R$ x.xxx,xx`)
   - Assign CATMAT, unit, packaging, alert flags
   - Output: `{"catmat": str, "un": str, "embalagem": str, "vmerc": float, ...}`

3. Optimize packaging (`otimizar_embalagem()`) — `srp_main.py:586–620`
   - Calculate QTD_OTM (optimized commercial qty) from QTD_SOL
   - Round up to packaging boundary (e.g., 2 parafusos → CX/100)
   - Output: `{"qtd_otm": int, "qtd_proc": int, "justificativa": str}`

4. Generate spreadsheet (`gerar_planilha()`) — `srp_main.py:770–880`
   - Create `output/processo_YYYYMMDD_hhmmss.xlsx` with two sheets
   - PEDIDO tab: original request summary
   - PROCESSO tab: full item table with CATMAT, qty columns, pricing formulas (TETO+30%, TETO+50%)
   - Save initial checkpoint

5. Research prices — **Choice of two paths:**

   **Path A: Token-Free (Dados Abertos)**
   - Call `precos_abertos.coletar_precos(catmat=...)` — query modulo-pesquisa-preco endpoint
   - Get all homologated prices for CATMAT within date range
   - `precos_abertos.compor_mediana(alvos=[v_mercado])` — select 2–3 sources near target price
   - Median = statistical middle of selected sources (≥ alvo when possible)
   - Update spreadsheet: MED.PNCP, Δ%, V.UNIT.TR columns

   **Path B: Token-Based SERPRO**
   - Bearer token from Compras.gov.br (expires ~10 min, decoded from JWT)
   - `pesquisar_todos_itens()` loop: for each item, hit SERPRO API `/pesquisa/itens/{sequencial}/{item_num}/fontes`
   - Manual source selection UI (enable/disable by ratio vs target)
   - Median calculated on enabled sources
   - Update spreadsheet + checkpoint save

6. Final spreadsheet — `output/processo_*.xlsx`
   - All columns filled: CATMAT, QTD, UN, EMBALAGEM/CONVERSÃO, DESCRIÇÃO, V.MERCADO, TETO±%, MED.PNCP, Δ%, V.UNIT.TR
   - Ready for TR generation, edital drafting

### Secondary Flow: Post-Homolog Execution (ARP)

1. Locate purchase (`arp_abertos.py:71–100`)
   - Input: UASG (744030), viability date range, or pregão number
   - Call Dados Abertos `/modulo-arp/2_consultarARPItem` — get homologated items
   - Output: list of `{"numeroAtaRegistroPreco": str, "numeroItem": int, "valorUnitarioHomologado": float, ...}`

2. Fetch real commitments (`arp_abertos.py:101–120`)
   - For each ATA, call `/modulo-arp/4_consultarEmpenhosSaldoItem`
   - Join on (ata, item_int): `saldo = registrada − empenhada`
   - Output: `{"quantidadeEmpenhada": int, "quantidadeRegistrada": int, "saldo": int}`

3. Calculate KPIs
   - Valor Homologado Total = Σ (valor_unit × qtd_registrada)
   - Valor Empenhado = Σ (valor_unit × qtd_empenhada)
   - Execução Financeira % = Empenhado / Homologado
   - Execução Física % = qtd_empenhada / qtd_registrada

### State Management

**Checkpoints (resume files):**
- `srp_state_*.json` — SERPRO price research resume (token expiry, completed items, next item)
- Saved after each item processed to allow resumption on token expiry
- Format: `{"token_exp": timestamp, "item_idx": int, "results": [...]}`

**Spreadsheet checkpoints:**
- After each major operation (packaging calc, price research), re-save Excel
- Allows manual inspection and incremental workflows

**No global singletons:** Each script invocation is independent; state passed via files/arguments

## Key Abstractions

**CATALOG dict:**
- Purpose: Map normalized keywords (unidecode + lowercase) to CATMAT/unit/packaging
- Location: `srp_main.py:53–116` — ~200 entries (parafuso, fibra optica, switch, etc.)
- Pattern: `"keyword": (catmat_str, unit_str, packaging_desc, qty_per_package)`
- Used by: `identificar_item()`, `gerar_descricao_tecnica()`

**Price Composition (compor_mediana):**
- Purpose: Select 2–3 price sources near a target (v_mercado) to form stable median
- Location: `precos_abertos.py:100–150`
- Pattern: Filter by ratio (`target × 0.70` to `target × 1.50`), pick those closest to target
- Key insight: Median NOT of all sources, but of a curated subset — reflects the SERPRO UI manual workflow

**Spreadsheet Formulas:**
- Purpose: Calculate derived columns (TETO+30%, TETO+50%, Δ%) automatically
- Location: Injected during `gerar_planilha()` and updated during price research
- Pattern: Cell references use `=` prefix; decimal/currency formatting applied

**CORS API Split:**
- Browser tools (HTML/JS) → Call PNCP API directly (CORS: `access-control-allow-origin: *`)
- Python scripts → Call Dados Abertos (no CORS, but richer — per-CATMAT, real commitments)
- Reason: Python can make arbitrary requests; browser sandbox blocks cross-origin without CORS

## Entry Points

**CLI (Pre-Contract Cycle):**
- Location: `skills/licitacao-publica/scripts/srp_main.py`
- Invocation: `python srp_main.py pedido.txt [--abertos|--cotacao N --token "Bearer..."] [--precos-link]`
- Triggers: Text/Excel file with request list
- Responsibilities:
  1. Parse input
  2. Identify products & fetch link prices
  3. Optimize packaging
  4. Generate initial spreadsheet
  5. Research prices (via Dados Abertos or SERPRO)
  6. Save final spreadsheet to `output/`

**CLI (Price Research Alternative):**
- Location: `skills/licitacao-publica/scripts/precos_abertos.py`
- Invocation: `python precos_abertos.py --catmat 467549 --alvo 585 --estado RJ`
- Triggers: Single-CATMAT price research (no request parsing)
- Responsibilities: Fetch homologated prices, compose median, output stats

**CLI (Post-Contract Execution):**
- Location: `skills/analise-arp/scripts/arp_abertos.py`
- Invocation: `python arp_abertos.py --uasg 744030 --ano 2024 --json execucao.json`
- Triggers: UASG + year
- Responsibilities: Collect homologated items, fetch real commitments, calculate KPIs, export JSON

**Browser Tool (v6 — SRP Processing):**
- Location: `tools/srp_licitacao.html`
- Entry: Open in browser, paste XLSX or item list, enter SERPRO token (optional, BYO)
- Triggers: User manual action
- Responsibilities:
  1. Tab 1: Load XLSX or paste items
  2. Tab 2: Enter token, select items for research
  3. Tab 3: View/export results as new XLSX

**Browser Tool (PNCP Public Search):**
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

**What happens:** Using a single CATMAT (e.g., 322027) for all items in a procurement → system fetches entire CATMAT pool (can be 1000s of prices) → median is uniform across all items, useless for price targeting.

**Why it's wrong:** Each item needs its own specific CATMAT so the search space is narrowed to similar products. A parafuso M6 and a fibra optica have vastly different price ranges; forcing one CATMAT pools them together.

**Do this instead:** `precos_abertos.py` and SERPRO API allow per-item CATMAT specification. Use `CATALOGO` lookup to assign item-specific CATMAT during identification phase (`identificar_item()`). If unsure, start with a broad CATMAT during search, inspect results, then refine.

### Reusing One Price Source for Multiple Items

**What happens:** Manual selection of one source "fits most items" → applies same source price to items with different specs/qty.

**Why it's wrong:** Violates IN SEGES 65/2021 requirement of ≥2–3 sources per item. Price source selection is per-item, not per-block.

**Do this instead:** `compor_mediana()` selects sources per item, filtered by `alvo` (v_mercado). If 2 items share the same CATMAT and similar prices, they can share the composed median (see `--simplificar` flag in `precos_abertos.py`), but never force-reuse.

### Deleting a Price Source Instead of Disabling

**What happens:** In SERPRO UI, permanently removing a source from the list (HTTP DELETE).

**Why it's wrong:** Audit trail is lost; no record of why the source was rejected. PNCP API only allows `PUT .../itens-cotacao-fonte/{id}` body `false` (disable), not delete.

**Do this instead:** Always disable sources via `PUT` body `false`. Filter outliers (ratio <0.30 or >3.0) during selection, don't delete.

### Treating TR Description = Search Description

**What happens:** Using the same detailed description (24 AWG cobre trançado...) for both TR and price search → search results are too specific, few sources match.

**Why it's wrong:** Search description should be generic (cable de rede) to maximize source pool and compose stable median. TR description must be detailed (performance-based, "ou equivalente") for procurement spec.

**Do this instead:** Keep `desc_busca` (simple) separate from `desc_tecnica` (detailed). Code comment in `srp_main.py:436` notes this pattern.

## Error Handling

**Strategy:** Fail-safe CLI with stderr logging; continue processing remaining items on single-item failure.

**Patterns:**
- Network timeouts: Retry up to 3×, then skip item with warning message to stderr
- Price extraction failure: Log reason (JSON-LD not found, regex no match), default to `None`, proceed without price
- EXCEL write-protect: Detect openpyxl `PermissionError`, suggest closing file in GUI, exit cleanly
- SERPRO token expiry: Decode JWT `exp`, warn before timeout, save state file for resumption
- PNCP HTTP 400/500: Log error detail, skip that cotacao/item, continue with next
- Packaging boundary (no match): Default to qty=1 (no optimization), flag in OBS column

## Cross-Cutting Concerns

**Logging:** Stderr for warnings/errors; stdout for progress (item #, price found, median composed). No log file; logs are transient. Messages in Portuguese (user-facing).

**Validation:** Input normalization via `norm()` (unidecode + lowercase); duplicate item consolidation by extracted model number; price bounds check (1 < price < 1,000,000).

**Authentication:** SERPRO token is Bearer string (JWT), user-provided from Compras.gov.br DevTools. Dados Abertos is public, no auth. Stored in script argument or HTML password field, never persisted.

**Internationalization:** All user-facing text (prompts, column headers, alerts) in pt-BR. Code comments in English where technical (API field names).

---

*Architecture analysis: 2026-07-06*
