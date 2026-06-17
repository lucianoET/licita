# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Brazilian public-procurement automation for **CMASM (UASG 744030)** under Lei 14.133/2021. Tooling that takes a raw material request and drives the full post-request licitação cycle: request → DFD/ETP/TR docs → process spreadsheet → PNCP price research → ARP/contract execution monitoring. Most logic lives in Claude skills (Portuguese); Python scripts and standalone HTML tools are the executable pieces.

Working language is **Portuguese** — code comments, docs, variable names, and user interaction are pt-BR.

## Layout

Two skills (source of truth = the dirs under `skills/`; `.skill` zips are built artifacts):

- `skills/licitacao-publica/` — pre-contract cycle (pedido→DFD→ETP→TR→planilha→PNCP). `SKILL.md` is the playbook, `references/*.md` load on demand per stage, `scripts/` are the executables.
- `skills/analise-arp/` — post-homologation: ARP/contract *execution* monitoring (what was actually bought vs the registered price). `scripts/arp_coleta.py` is the parametrized collector.
- `tools/` — standalone tools (open in browser, no server). `srp_licitacao.html` is the main one (**v6**: SERPRO token API + optional Anthropic AI for CATMAT/descrições + XLSX import — *not* the PNCP public scan). `pncp_price_lookup.html` / `pncp_carona_finder.html` do the PNCP public scan. Plus `pesquisa_precos_cmasm.html`, `pncp_carpintaria_srp.jsx`, `cmasm_pesquisa_automatizada.user.js`. All themed gov.br (DSGOV) light.
- `docs/` — PNCP/SERPRO API manuals, `pncp_pesquisa_metodologia.md`, usage guides.
- `examples/` — sample pedidos; `examples/samples/` generated `.xlsx`/`.docx`.
- `build.sh` → `dist/*.skill` (zips each `skills/*`). `dist/` is gitignored.

## Commands

```bash
pip install openpyxl unidecode requests          # deps

# Request → process spreadsheet (no prices)
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt

# Request → spreadsheet + PNCP price research (needs token)
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt --cotacao 1187422 --token "Bearer eyJ..."

# Only download the PNCP CSV report for an existing cotação
python skills/licitacao-publica/scripts/srp_main.py --relatorio 1187422 --token "Bearer eyJ..."

# Token-FREE price research by CATMAT (Compras Dados Abertos)
python skills/licitacao-publica/scripts/precos_abertos.py --catmat 467549 --estado RJ --meses 12
python skills/licitacao-publica/scripts/precos_abertos.py --selftest   # offline stats check

# ARP execution, token-free (Dados Abertos modulo-arp 2+4 joined)
python skills/analise-arp/scripts/arp_abertos.py --uasg 744030 --ano 2024 [--json out.json]
python skills/analise-arp/scripts/arp_abertos.py --selftest

./build.sh                                        # package skills → dist/*.skill
```

No test suite, no linter. Scripts run directly. `srp_main.py` writes to `output/` (cwd-relative).

## How the pieces fit

**`srp_main.py`** — single-file pipeline, stdlib `urllib` only:
`ler_pedido_*` → `processar_pedido` (identifies CATMAT/packaging via the local `CATALOGO`/`PRECOS_REFERENCIA` dicts, consolidates duplicate items by extracted model number) → `gerar_planilha` (openpyxl, two sheets PEDIDO + PROCESSO with live Excel formulas) → `pesquisar_todos_itens` (SERPRO price API). Spreadsheet is re-saved after every item as a checkpoint.

**`srp_por_item.py`** — the *correct* per-item methodology (uses `requests`). Hard-coded `ITENS` table of `(catmat, desc, un, v_mercado, overhead)`. Resumable via JSON state file (`srp_state_*.json`), prioritizes high-value items, watches token expiry. Use this pattern over `srp_main.py`'s generic-CATMAT approach when accuracy matters.

**`analise-arp/scripts/arp_coleta.py`** — read-side: parametrized CLI that pulls homologated items/results/ATAs from the public PNCP API and execution data (empenhada/saldo) from Contratos.gov.br. `scraper_execucao_pregao90028.py` sits beside it as the hardcoded single-pregão predecessor — kept for reference, prefer `arp_coleta.py`.

## Domain rules that drive the code (don't break these)

These come from IN SEGES/ME 65/2021 and are baked into the price-research logic:

- **Price research is per-item, never per-block.** Each cotação item gets its own specific CATMAT, own source search, own manual source selection. Reusing one generic CATMAT (e.g. `322027`) across all items pulls the whole CATMAT pool → uniform useless median. This is the central correctness rule; see `docs/pncp_pesquisa_metodologia.md`.
- **PNCP item quantity is ALWAYS 1**, regardless of the process quantity.
- **Never delete a price source** — only disable it with `PUT .../itens-cotacao-fonte/{id}` body `false`.
- **Source selection:** enable 2–3 sources near the target price (`v_mercado × 1.30`); ≥1 must be governmental (SISRP/SISPP); disable outliers (ratio <0.30 or >3.0). Median should land at/below the target.
- **TR descriptions by performance, not exclusive brand** — always append "ou equivalente/superior" (art. 41, I). Min 3 price sources or it violates the IN.

## Government APIs & the CORS split (important)

`docs/apis_governo.md` is the live-verified endpoint map. Key architectural constraint:

- **Browser tools can only call PNCP / Anthropic** (CORS): the PNCP-scan tools (`pncp_price_lookup`, `pncp_carona_finder`) hit `pncp.gov.br/api/*` (`access-control-allow-origin: *`): scan `contratacoes/publicacao` → `itens` → `resultados`. `codigoModalidadeContratacao` is **required** (omit → HTTP 400); the objeto-keyword gate must be OR-any, not AND-all (AND zeroes results — this was the search bug). `srp_licitacao.html` (v6) instead uses the SERPRO token API + Anthropic (key is BYO in a password field, sent browser-side).
- **Python scripts use Compras Dados Abertos** (`dadosabertos.compras.gov.br`) — richer, by-CATMAT, no token, but **no CORS** so browser-unusable. `precos_abertos.py` (prices) and `arp_abertos.py` (ARP execution) are the token/cookie-free replacements for the SERPRO and scraper flows. `tamanhoPagina` must be 10–500.
- Portal da Transparência needs a free token (header `chave-api-dados`), server-side only.

## SERPRO price API (token-gated)

Base: `https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend`. Bearer token is captured manually from Compras.gov.br DevTools and **expires in ~10 min** — scripts decode the JWT `exp` and warn/checkpoint before it dies. Process ~30 items per token. Endpoints and the full selection algorithm are documented in `docs/pncp_pesquisa_metodologia.md` and `skills/licitacao-publica/references/planilha.md` — read those before touching API calls.

## CMASM defaults (reuse, don't re-ask)

UASG `744030` · OM "Centro de Mísseis e Armas Submarinas Almirante Luiz Antonio Pinto de Neves" · entrega "Ilha do Engenho, s/n° – Porto Velho – São Gonçalo/RJ, seg–sex 9h–15h" · foro Justiça Federal/RJ. Item table always goes as a separate Anexo I to the TR.
