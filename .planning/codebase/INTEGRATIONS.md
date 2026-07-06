# External Integrations

**Analysis Date:** 2026-07-06

## APIs & External Services

**Government Procurement (Lei 14.133/2021):**

1. **PNCP (Portal Nacional de Contratações Públicas)**
   - Base: `https://pncp.gov.br/api`
   - Public, no authentication, CORS enabled
   - Used by: Browser tools (`tools/pncp_price_lookup.html`, `tools/pncp_carona_finder.html`, `tools/pesquisa_precos_cmasm.html`)
   - Endpoints:
     - `GET /consulta/v1/contratacoes/publicacao` - List public procurement processes (requires `codigoModalidadeContratacao`)
     - `GET /consulta/v1/atas` - Price registration records (ATAs)
     - `GET /pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens/{n}/resultados` - Homologated item price (`valorUnitarioHomologado`)
     - `GET /search/?q=...&tipos_documento=edital` - Full-text search
   - Python integration: `skills/analise-arp/scripts/arp_abertos.py` reads ATA and item data

2. **Compras.gov.br Dados Abertos**
   - Base: `https://dadosabertos.compras.gov.br`
   - Public, no authentication, **server-side only (no CORS)**
   - Used by: Python scripts (price research, ARP execution)
   - Endpoints:
     - `modulo-pesquisa-preco/1_consultarMaterial?codigoItemCatalogo={catmat}` - Homologated prices by CATMAT (material code)
     - `modulo-pesquisa-preco/3_consultarServico?codigoServico={catser}` - Homologated prices for services
     - `modulo-arp/2_consultarARPItem?codigoUnidadeGerenciadora=` - ARP items (value, qty, supplier)
     - `modulo-arp/4_consultarEmpenhosSaldoItem?numeroAta=` - Actual encumbrance/balance per item
     - `modulo-material/4_consultarItemMaterial` - CATMAT catalog
     - `modulo-servico/6_consultarItemServico` - CATSER catalog
     - `modulo-fornecedor/1_consultarFornecedor?cnpj=` - Supplier SICAF data
   - Implementations: 
     - `skills/licitacao-publica/scripts/precos_abertos.py` - Token-free price research with median composition
     - `skills/analise-arp/scripts/arp_abertos.py` - Post-homologation execution monitoring (no token, no cookie)

3. **SERPRO Price API (Token-gated)**
   - Base: `https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend`
   - Authentication: Bearer token (expires ~10 minutes), captured from Compras.gov.br browser DevTools
   - Used by: `skills/licitacao-publica/scripts/srp_por_item.py` (official per-item price research)
   - Endpoints: Documented in `docs/pncp_pesquisa_metodologia.md` (specific endpoints for source listing, median calculation)
   - Process: Query by CATMAT → collect sources → select 2-3 by target price → compute median → register in PNCP cotação
   - Checkpointing: JSON state file (`srp_state_*.json`) tracks progress; resumes if token expires

**Supporting APIs:**

4. **Anthropic Claude API (Optional)**
   - Base: `https://api.anthropic.com/v1/messages`
   - Authentication: API key (BYO, stored in browser password field, not persisted)
   - Used by: `tools/srp_licitacao.html` only (optional CATMAT suggestion + description cleanup)
   - Model: `claude-sonnet-4-20250514`
   - Purpose: Auto-extract CATMAT code and clean product descriptions from item list
   - Headers: `x-api-key`, `anthropic-version: 2023-06-01`, `Content-Type: application/json`

5. **BrasilAPI (Subsidiary lookup)**
   - Base: `https://brasilapi.com.br`
   - Public, no authentication, CORS enabled
   - Endpoints:
     - `GET /api/cnpj/v1/{cnpj}` - Supplier CNPJ lookup (legal name, CNAE, status)
     - `GET /api/ncm/v1?search={termo}` - NCM code search
   - Used by: Documentation reference (`docs/apis_governo.md`); not currently implemented in codebase

6. **Portal da Transparência**
   - Base: `https://api.portaldatransparencia.gov.br`
   - Authentication: `chave-api-dados` header (free token, requires gov.br Prata/Ouro account)
   - Server-side only; not rate-limited
   - Endpoints: Licitações, contratos, despesas (CEIS/CNEP sanctions)
   - Used by: Documentation reference; not currently implemented in codebase

## Data Storage

**Databases:**
- None - Pure procedural scripts, state stored as files

**File Storage:**
- Local filesystem only
  - Input: `examples/pedido_*.txt` / `examples/*.xlsx` (request text or spreadsheet)
  - Output: `output/` directory (PNCP spreadsheets: `.xlsx` files with PEDIDO + PROCESSO sheets)
  - State: `srp_state_*.json` (checkpoint for resumable SERPRO API research)

**Caching:**
- None - All API calls are live; no persistent cache

## Authentication & Identity

**Auth Provider:**
- Custom: Manual token capture + JWT decode

**Approaches:**
1. **SERPRO Bearer token**: Captured manually from Compras.gov.br browser console (DevTools) before research starts
   - Encoded as JWT; scripts decode `exp` timestamp and warn before expiry
   - ~10 min TTL; resumable via `srp_state_*.json` checkpoint
   
2. **Portal da Transparência token**: Free signup at `portaldatransparencia.gov.br/api-de-dados/`
   - Sent as `chave-api-dados` header
   - Not implemented in current codebase

3. **Anthropic API key**: Optional, user-provided in browser password field (`tools/srp_licitacao.html`)
   - Not stored; cleared on page reload
   - Used for CATMAT suggestion only

4. **No authentication required**:
   - PNCP public API (browser fetch)
   - Dados Abertos (Python urllib, no header auth)
   - BrasilAPI (public, CORS `*`)

## Monitoring & Observability

**Error Tracking:**
- None - Errors printed to stderr/stdout, logged to browser console

**Logs:**
- Python: Print to `sys.stderr` for errors, `sys.stdout` for progress
- Browser: DevTools console; internal log buffer in `tools/srp_licitacao.html` (max 180px height)
- No external log aggregation

## CI/CD & Deployment

**Hosting:**
- No server deployment; tools are:
  - CLI scripts: Run locally via `python3 <script>`
  - HTML tools: Open in browser (file:// or served via HTTP)
  - Skills: Packaged as `.skill` zips, deployed to Anthropic Claude Code environment

**CI Pipeline:**
- None - No GitHub Actions, Jenkins, or similar
- Manual: `./build.sh` to package skills; no automated testing or linting

## Environment Configuration

**Required env vars:**
- None - All configuration is hardcoded in Python dicts or passed as CLI args

**Example CLI args:**
```bash
python srp_main.py pedido.txt --cotacao 1187422 --token "Bearer eyJ..."
python precos_abertos.py --catmat 467549 --estado RJ --meses 12
python arp_abertos.py --uasg 744030 --ano 2024
```

**Secrets location:**
- SERPRO Bearer token: Captured manually from browser, passed as `--token` arg
- Anthropic API key: Typed in browser password field (v6 of `srp_licitacao.html`), sent directly to `api.anthropic.com`
- No `.env` file; no secrets stored in git

## Webhooks & Callbacks

**Incoming:**
- None - All systems are pull-based (scripts query APIs, browser tools fetch on-demand)

**Outgoing:**
- None - Scripts read and write to local files and APIs; no webhook delivery

## CORS Constraints (Critical)

Browser tools can only call endpoints with `Access-Control-Allow-Origin: *`:
- ✅ PNCP API (`pncp.gov.br/api/*`)
- ✅ Anthropic API (when API key is provided)
- ✅ BrasilAPI
- ❌ Dados Abertos (no CORS header → use Python scripts only)
- ❌ SERPRO API (no CORS → use Python scripts only)
- ❌ Portal da Transparência (no CORS → use Python scripts only)

**Implementation split:**
- `tools/*.html` → PNCP (public) + Anthropic (BYO key)
- `skills/*/scripts/*.py` → Dados Abertos (primary) + SERPRO (token) + Portal (key, not used)

---

*Integration audit: 2026-07-06*
