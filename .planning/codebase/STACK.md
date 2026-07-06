# Technology Stack

**Analysis Date:** 2026-07-06

## Languages

**Primary:**
- Python 3 - Scripts for procurement process automation, price research, and ARP execution (`skills/*/scripts/*.py`)
- JavaScript/HTML5 - Browser-based tools for PNCP search and price research (`tools/*.html`)

**Secondary:**
- Bash - Build automation and CI/CD (`build.sh`)

## Runtime

**Environment:**
- Python 3.x (no version pinned; stdlib-heavy design)
- Node.js ecosystem (frontend tooling via CDN only; no npm project)

**Package Manager:**
- pip (Python)
  - Lockfile: Not present; dependencies manually installed
  - Installation via: `pip install openpyxl unidecode` (see `docs/Instalar dependências.md`)

## Frameworks

**Core:**
- openpyxl 0.18+ - Excel spreadsheet generation and manipulation (`skills/licitacao-publica/scripts/srp_main.py`)
- requests - HTTP library for API calls (`skills/licitacao-publica/scripts/srp_por_item.py`, `skills/analise-arp/scripts/`)
- urllib (stdlib) - HTTP requests without external dependencies (`skills/licitacao-publica/scripts/precos_abertos.py`, `skills/analise-arp/scripts/arp_abertos.py`)

**Browser/Frontend:**
- XLSX.js (CDN) v0.18.5 - Excel import/export in browser (`tools/srp_licitacao.html`)
- Fetch API (native) - HTTP client in browser tools
- gov.br Design System CSS (DSGOV) - Padrão Digital de Governo styling (`https://cdngovbr-ds.estaleiro.serpro.gov.br/design-system/`)

## Key Dependencies

**Critical:**
- openpyxl - Required for all spreadsheet generation (PEDIDO and PROCESSO sheets with formulas)
- requests - Used for SERPRO API token-based price research (`srp_por_item.py`)
- unidecode - Unicode normalization for CATMAT lookups and item descriptions

**Infrastructure:**
- concurrent.futures (stdlib) - Thread pooling for parallel API calls (`srp_por_item.py`)
- json (stdlib) - JSON parsing for all API responses
- urllib.request/parse/error (stdlib) - HTTP and URL encoding (baseline for token-free scripts)
- statistics (stdlib) - Median calculation for price composition (`precos_abertos.py`)
- argparse (stdlib) - CLI argument parsing (all scripts)

## Configuration

**Environment:**
- Manually captured SERPRO Bearer tokens (10 min expiry, decoded JWT)
- Anthropic API key optional (browser password field in `srp_licitacao.html`, NOT persisted)
- Compras.gov.br UASG/OM details hardcoded in Python config dicts (`CONFIG` in `srp_main.py`, CMASM default `744030`)

**Build:**
- `build.sh` - Packages each `skills/<name>/` as a `.skill` zip file (excludes `__pycache__`, `.pyc`)
- Output: `dist/*.skill` (gitignored)

## Platform Requirements

**Development:**
- Python 3.x with pip
- Bash shell
- Text editor (scripts are plain Python)
- Browser with JavaScript enabled (for HTML tools)

**Production:**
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

---

*Stack analysis: 2026-07-06*
