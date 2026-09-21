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
- `tests/` — pytest suite (root-level). `conftest.py` puts `skills/licitacao-publica/scripts/` on `sys.path`.
- `.planning/` — GSD artifacts (ROADMAP/STATE/phases). Current milestone state lives in `.planning/STATE.md`.
- `build.sh` → `dist/*.skill` (zips each `skills/*`). `dist/` is gitignored.

Old scratch copies (loose `.py`/`.html`/`.xlsx`, `licitacao-publica-v2/`, `srp_licitacao_v2..v5.html`, zips) were moved to `_arquivo/2026-09-16/` (gitignored) — never edit or restore from there; only tracked `skills/licitacao-publica/`, `skills/analise-arp/` and `tools/*` are canonical. `build.sh` only packages dirs whose `SKILL.md` is tracked. `~/.claude/skills/analise-arp` is a symlink to `skills/analise-arp` (old copy in `~/.claude/skills-backup/`).

## Commands

```bash
# Ubuntu is PEP 668-managed — use the repo venv, not system pip
.venv/bin/pip install openpyxl requests pytest python-docx

# Tests (624 in tests/; no pytest.ini/pyproject — conftest.py does the path setup)
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest tests/test_precos_abertos.py -q                    # one file
.venv/bin/python -m pytest -q -k compor_mediana                               # one case
python skills/licitacao-publica/scripts/precos_abertos.py --selftest          # offline lib check

# Request → process spreadsheet (no prices)
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt

# Request → spreadsheet + PNCP price research (needs token)
python skills/licitacao-publica/scripts/srp_main.py examples/pedido_exemplo.txt --cotacao 1187422 --token "Bearer eyJ..."

# Only download the PNCP CSV report for an existing cotação
python skills/licitacao-publica/scripts/srp_main.py --relatorio 1187422 --token "Bearer eyJ..."

# Token-FREE price research by CATMAT (Compras Dados Abertos)
python skills/licitacao-publica/scripts/precos_abertos.py --catmat 467549 --estado RJ --meses 12
python skills/licitacao-publica/scripts/precos_abertos.py --sicaf 01.968.236/0001-89   # situação do fornecedor
python skills/licitacao-publica/scripts/precos_abertos.py --selftest   # offline stats check

# ARP execution, token-free (Dados Abertos modulo-arp 2+4 joined)
python skills/analise-arp/scripts/arp_abertos.py --uasg 744030 --ano 2024 [--json out.json]
python skills/analise-arp/scripts/arp_abertos.py --uasg 744030 --ano 2024 --adesoes   # + caronas (1 req/item)
python skills/analise-arp/scripts/arp_abertos.py --selftest

# DFD/ETP/TR from Claude-written JSON (validates; writes nothing on ERRO)
python skills/licitacao-publica/scripts/docs_processo.py etp examples/conteudo_etp_exemplo.json --saida output/
python skills/licitacao-publica/scripts/docs_processo.py tr  conteudo_tr.json --planilha output/SRP_PROCESSO.xlsx

# Approved MCP → cotação in the user's real Compras.gov account → MCP (stage 3; 600 s token)
python skills/licitacao-publica/scripts/compras_sessao.py --capturar                         # token from the browser
python skills/licitacao-publica/scripts/pesquisa_compras.py --arquivo MCP.xlsx --criar
python skills/licitacao-publica/scripts/pesquisa_compras.py --arquivo MCP.xlsx --continuar   # after a new capture
python skills/licitacao-publica/scripts/pesquisa_compras.py --arquivo MCP.xlsx --status      # ledger only, no network
python skills/licitacao-publica/scripts/pesquisa_compras.py --arquivo MCP.xlsx --painel      # <MCP>.painel.html, no network

./build.sh                                        # package skills → dist/*.skill
```

No linter/formatter, no CI. Scripts run directly. `srp_main.py` writes to `output/` (cwd-relative).

## How the pieces fit

**CATMAT discovery:** `pa.sugerir_catmat(termo)` = PDM lookup (the PDM *name* is the product noun; the class name is useless as an index) → items of the PDM → ranked by how many purchases each CATMAT had, tallied from the painel with `tipo=codigoPdm`. `pa.conferir_catmat(catmat, termo)` compares the catalogue **noun** (text before the first comma) with the item. The ~15k PDM catalogue is cached on disk for 30 days (`CATALOGO_PDM_CACHE`, default `~/.cache/dev_licita/catalogo_pdm.json`). CLI: `--sugerir "fita isolante"`, `--conferir 410467 "fita isolante"`. **A CATMAT whose description differs from the item is NOT a defect** — it is a search key, and the user deliberately picks whatever item lets the median be composed near the target (e.g. tractor bolts bought under "cabeça cilíndrica"). `srp_main._avaliar_catmat` therefore alerts on the MEDIAN, not on the description: zero sources, or composed median more than `TOL_MEDIANA_ALVO_PCT` (20%) away from the target. The catalogue description goes into the alert as context, plus the most-purchased CATMATs for the term; the script never swaps the CATMAT by itself. Entries in the local `CATALOGO` dict (e.g. `322027`=FONTE ALIMENTAÇÃO for cameras, `410467`=SACOLA for fita isolante, `150413`=BUCHA for parafuso) are kept on purpose — check them with `--conferir` only when the median does not reach the target.

**Price sources (PRECO-05):** `pa.coletar_precos()` (painel de preços, `modulo-pesquisa-preco`) and `pa.coletar_contratacoes()` (homologated items of Lei 14.133 contracts, `modulo-contratacoes`) both return sources in the SAME normalised shape, so `compor_mediana`/`estatisticas`/`auditar` take either. `pesquisar_abertos` complements the painel with contratações when it finds fewer than `MIN_COMPLEMENTAR` (3) sources; the audit records the mixed origins. Contratações: 365-day window max, `tamanhoPagina` 10..500.

**Tests never touch the network** — `tests/conftest.py` has an autouse fixture that makes `pa._get` raise; simulate with your own monkeypatch of `_get`/`coletar_*`.

**Busca textual (PRECO-01):** `pa.coletar_pncp_texto(texto)` finds the contract by the item's own words when no CATMAT yields prices: `/api/search` → compra's `/itens` → item's `/resultados`, returning sources in the same shape as the other collectors. The search API is undocumented and hostile — `tem_resultado` is accepted and ignored, an unknown param name is ignored silently and returns everything, and the connection drops at random — so params go through a whitelist (`_params_busca` raises on anything else) and `buscar_pncp` falls back to the documented `contratacoes/publicacao` scan. The keyword gate is OR-any (AND zeroes it), so sources are ranked by `palavras_casadas` and the weak tier is dropped when the top tier already has `MIN_FONTES`. Caps exist because one real contract took 92 s just to list items: `TIMEOUT_PNCP`, no retry on `/itens`, `MAX_COMPRAS_PNCP`, `MAX_ITENS_POR_COMPRA` and `LIMITE_BUSCA_S` (a blown deadline is recorded as a falha, never silent). In `srp_main` the text search is the **last resort** and its cache is keyed **by term, not by CATMAT** — items sharing a generic CATMAT (322027) are different products and must not inherit each other's sources.

**Median band (fixed 2026-09-18):** `compor_mediana` only composes from sources inside `[alvo/3, alvo*3]`. It used to fall back to *all* prices when fewer than two were in band, which produced medians built from sources that represent nothing (a Starlink case at R$ 990 "composing" a R$ 65 screw, and a single R$ 30.79 source standing as the median for a R$ 585 camera). Now: one source in band → that one, with an alert; none → **no median**, and `_avaliar_catmat` reports that the CATMAT does not sustain the target.

**SICAF (PRECO-03):** `pa.consultar_fornecedor(ni)` hits `modulo-fornecedor/1_consultarFornecedor` (token-free; **`ativo=true` is mandatory** — omitting it returns 404, and `ativo=false` returns empty, so *not found = no active registration*) and caches per run. `pa.anotar_sicaf(fontes)` writes `fonte["sicaf"]`; `auditar` carries it per source and alerts when an **enabled** source's supplier is not habilitado a licitar — it never drops the source (the IN asks for justification, not silent deletion). `srp_main` only checks the sources that compose the median (or the first `LIMITE_SICAF`=10 when there is no target): the painel returns up to 100 sources per item and one lookup each would burn the rate limit for nothing. Result goes in the FONTES sheet's SICAF column.

**Audit trail (LIB-02):** `pa.auditar(catalogo, fontes, alvo, composta, parametros, item, descricao)` returns the IN 65/2021 record for one item (every source consulted, enabled/disabled + reason, method, median, endpoint, params, alerts). `srp_main.pesquisar_abertos` now returns `(processados, auditoria)`; `gerar_planilha(..., auditoria=...)` writes the **FONTES** sheet and `salvar_auditoria()` writes `<planilha>_auditoria.json`. Alerts: <3 enabled sources, no SISRP/SISPP source, and same CATMAT reused across items (block-research violation).

**`precos_abertos.py` is the shared price lib** (Phase 1 consolidated the 4 duplicate implementations into it). Every other price script does `sys.path.insert(0, dirname(__file__))` + `import precos_abertos as pa` — `srp_main.py`, `srp_por_item.py`, `fase1_carpintaria_precos.py`. Public surface: `coletar_precos()`, `pesquisar()`, `compor_mediana()`, `estatisticas()`, `simplificar_similares()`, `_parse_preco_br()`, `decode_jwt_exp()`. **Put new price sources / median logic here, not in the callers** — a fix in a caller is a fix in one of four places. The pytest suite covers `compor_mediana`, `estatisticas`, `_parse_preco_br`, `decode_jwt_exp`, `simplificar_similares`, `srp_main._chave_consolidacao`/`_id_de_resposta`/`buscar_id_item`/`gerar_planilha`, `srp_por_item.planejar_fontes`/`load_state` and `fase1.obter_token`; change any of those, run the suite.

**`srp_main.py`** — single-file pipeline, stdlib `urllib` only:
`ler_pedido_*` → `processar_pedido` (identifies CATMAT/packaging via the local `CATALOGO`/`PRECOS_REFERENCIA` dicts, consolidates duplicate items by extracted model number) → `gerar_planilha` (openpyxl, two sheets PEDIDO + PROCESSO with live Excel formulas) → `pesquisar_todos_itens` (SERPRO price API). Spreadsheet is re-saved after every item as a checkpoint.

**`srp_por_item.py`** — the *correct* per-item methodology (uses `requests`). Hard-coded `ITENS` table of `(catmat, desc, un, v_mercado, overhead)`. `planejar_fontes()` is the pure source-selection rule (enabled sources == composed-median sources, ≥1 governmental kept). Flow runs only in `main()` (import is side-effect free). Resumable via JSON state file (`srp_state_<cot>.json` in cwd, override `SRP_STATE`; corrupted state aborts), prioritizes high-value items, watches token expiry. Token for `fase1_carpintaria_precos.py` comes from `SERPRO_TOKEN` or argv — never paste it in the source. Use this pattern over `srp_main.py`'s generic-CATMAT approach when accuracy matters.

**`docs_processo.py`** — DFD/ETP/TR assembler (Phase 2). Claude *writes* the section texts into a JSON (`references/conteudo-json.md`); the script validates and renders: `<TIPO>_campos.txt` (one plain-text block per Compras.gov field), `<TIPO>.docx` (Arial 12, 2 cm, RASCUNHO header), and for TR `TR_AnexoI.xlsx/.csv`. `ESTRUTURA` is the single source of section order/titles/mandatory flags, and both ETP and TR were verified field-by-field against real system output (`examples/samples/`, untracked PDFs). ETP follows the **ETP Digital screen** (IN SEGES/ME 58/2022 art. 9º; mandatory I, V, VI, VII, XIII; law art. 18 uses a different order): 14 keys including `area_requisitante`, and `"offset": 1` because the screen's field 1 is "Informações Básicas" (system-filled) — so the generated blocks are numbered 2..15 exactly like the screen, and the item table is inserted by the system inside field 6. Titles are the screen's, not the IN's paraphrase (`resultados` prints as BENEFÍCIOS A SEREM ALCANÇADOS, `viabilidade` as DECLARAÇÃO DE VIABILIDADE). DFD Decreto 10.947/2022 art. 8º, and the TR follows the **CGU/AGU model** ("TR – Aquisições", DEZ/2025) — 12 sections, all mandatory, in the order the TR Digital prints, verified against the signed `examples/samples/TR744030_000046_2026_assinado.pdf`: sanções is **7**, not last, and there is no `garantia`/`obrigacoes` key (garantia goes inside `execucao`; obligations live in the annex — `REALOCADAS` turns the old keys into an error that says where the text belongs). Any ERRO (missing mandatory section, brand without "ou equivalente", table in TR body, item without price, valor_total ≠ items) blocks all output. `--planilha` overrides JSON items. No AI/network inside the script. `references/conteudo-json.md` and `etp.md` are tested against `ESTRUTURA` — change both together.

**`mcp_processo.py`** — Mapa Comparativo de Preços: one `.xlsx` per process (ITENS/PROCESSO/FONTES), the starting point every later stage reads. Builds from `srp_main.processar_pedido`, fills the CMASM defaults of `docs_processo.CMASM` into the PROCESSO sheet, and takes store prices as data via `aplicar_precos_web` (the browser work is Claude's, not the script's — and a price without a link is refused outright). With no store price, `alvo_pela_pesquisa` falls back to `pa.coletar_pncp_texto` and the **median becomes the target, with no overprice** — it is already a public price, freight and margin included; neither works → `PENDENTE`. The target is a **live formula**, so `ler_mcp` opens the file `data_only=False` and recomputes it instead of trusting openpyxl's cached value, which is `None` for a file never opened in Excel; the signature hashes the raw cell (`_alvo_bruto`). Beware `_cel(ws, l, c, None)` — openpyxl ignores the `None` and keeps the old value, so clearing a cell needs `_apagar`. `aprovar()` first reconciles every row that has a store price (restores the formula over the literal the PNCP fallback wrote, drops the `PENDENTE`/`ALVO DA PESQUISA` status and the median note in OBS — a row with a price has no missing-price status), then validates and stamps status/date/`assinatura_itens`. That signature covers DESCRIÇÃO (TR), UN, QTD, PREÇO WEB, **LOJA, LINK**, OVERPRICE and the raw target — the link is the auditable source under IN 65/2021 — but not OBS/MOTIVO/GRUPO or CATMAT/MEDIANA, which is what lets the price stage write into an approved MCP. `conferir_aprovacao()` is what later stages call to refuse an MCP that changed after approval. The TR description belongs to the user — the price stage writes only CATMAT, MEDIANA and the FONTES sheet. See `skills/licitacao-publica/references/mcp.md`.

**`pesquisa_compras.py`** — stage 3: approved MCP → cotação in the user's *real* Compras.gov account → MCP. Reads the MCP with `mcp_processo.ler_mcp`, refuses to touch the network unless `conferir_aprovacao` passes, creates the cotação, posts the whole item list in one call, then for each item tries CATMAT candidates **on the item itself**, searches homologated purchases, posts the MCP's internet price as a manual source (IN 65 art. 5º III), composes the median toward the target and pins the MEDIANA method — writing CATMAT and median back with `mcp_processo.sincronizar_pesquisa`. **It never concludes the cotação**: that is the user's act on screen, after reading the per-item report (`A REVISAR` block: PENDENTE items *and* items whose Δ% left the 10% tolerance). Reentrant through the ledger `<MCP>.cotacao.json` — the token lives 600 s with no renewal, so stopping mid-list is the normal case, not a failure; the ledger holds the cotação id, each item's `idItemCotacao` and its stage, and the cycle syncs the spreadsheet **before** raising `SessaoAcabando`. `POST /v1/itens-cotacao/cotacao/{id}` returns no ids (only `mensagemPesquisaCompras`), so the ids come from reading the cotação back and reconciling on (`descricao`, `codigo`, `quantidade`); the cotação is also read *before* the POST so items the user created by hand are not claimed. Never delete the ledger of an open cotação — `--criar` would open a second one. CLI: `--criar`, `--continuar`, `--status` (ledger only, no network) and `--painel`, which writes `<MCP>.painel.html` — ledger + spreadsheet in one read-only page (description, the unit/quantity that actually went to the cotação, target, CATMAT, median, Δ%, what needs a human, link to the cotação). **The page computes nothing**: `dados_do_painel` calls the same `_resultado_do_item` / `_fora_da_tolerancia` / `_a_revisar` as the terminal report, and the JS only filters, sorts and draws — a second copy of the rule in JavaScript would let the panel and the terminal disagree about an official price record. It shouts when the MCP signature no longer matches the ledger's. Self-contained file: no CDN, opens by double click, prints. The frontend has **no per-item URL** (nine routes, only `manter-cotacao-basica/:id` takes a parameter), so nothing links deeper than the cotação. See `skills/licitacao-publica/references/mcp.md` § "Etapa 3".

**`compras_sessao.py`** — authenticated client for the SERPRO Pesquisa de Preços backend. `--capturar` brings the Bearer from the browser's localStorage (local one-shot HTTP listener) into `~/.config/dev_licita/compras_sessao.json` (mode 600) without the token ever passing through the terminal; `--status` shows what is stored, `--sondar <cotação>` maps the API contract read-only. Every method returns `{status, corpo, erro}` and **never raises on HTTP** (status 0 = transport failure); `Sessao.valida(folga=)` is how callers stop before the 600 s expire, and `conferir_corpo(schema, corpo)` validates a request body against the bundled OpenAPI before it is sent. `Sessao.baixar` exists next to `pedir` because the cotação's PDF report is `application/pdf` and `pedir` decodes as text. There is **no working renewal route** — `--renovar` only probes candidates.

**`analise-arp/scripts/arp_abertos.py`** — token-free ARP execution: `modulo-arp/2` (item homologado) joined with `modulo-arp/4` (empenho/saldo real — the `quantidadeEmpenhada` of endpoint 2 is always zero). `--adesoes` (PRECO-04) adds `modulo-arp/5` per item and checks Lei 14.133 art. 86: **50%** per aderente (`LIMITE_ORGAO_PCT`) and **200%** in total (`LIMITE_TOTAL_PCT`) of the registered quantity; alerts land in `alertas_adesao` per line. The item's own `maximoAdesao` field was checked against all 388 items of UASG 744030/2024 and is *always* exactly 2× the registered quantity — it only materialises §5º, so there is nothing to gain by preferring it over the computed limit.

**Rate limit (HTTP 429):** Dados Abertos throttles bursts (`--adesoes` is one request per item) and used to silently truncate the report — 388 items became 111. `arp_abertos.py` and `precos_abertos.py` now go through `_obter()`, which retries honouring the advertised "Try again in N seconds" (`_segundos_do_429`, `TENTATIVAS=4`); a page that still fails is recorded in `falhas()` and flips `coleta_incompleta()`, which `main()` prints as **COLETA INCOMPLETA** and writes into the `--json`. **Never report numbers from an incomplete collection as totals.**

**`analise-arp/scripts/arp_coleta.py`** — read-side: parametrized CLI that pulls homologated items/results/ATAs from the public PNCP API and execution data (empenhada/saldo) from Contratos.gov.br. `scraper_execucao_pregao90028.py` sits beside it as the hardcoded single-pregão predecessor — kept for reference, prefer `arp_coleta.py`.

## Domain rules that drive the code (don't break these)

These come from IN SEGES/ME 65/2021 and are baked into the price-research logic:

- **The price research produces a price REFERENCE, not a specification.** The TR spec defines what is bought; the CATMAT picked during research is only a search key and must never be copied into the TR. Target price = market/internet price x overprice, and it comes from outside the research.
- **CATMAT may be SIMILAR, not exact.** Search the plain product word, pick a CATMAT with enough contracts, quantity is always 1. Each process item still gets its own source selection and its own median composed to its own target.
- **One research item may serve several TR items** when they are variants with close targets (screw M2/M3/M4). Threshold in code: targets within **30%** (`srp_main.TOL_COMPARTILHAMENTO_PCT`) The alert is **per item**, not per group: the band starts at the group's lowest target, items inside it get the shared-research justification, and only the ones outside (or an item with no target at all) are flagged — a single odd item no longer accuses its legitimate siblings. → logged as justification in the audit trail; beyond that it is block-research and `--abertos` raises an alert. Reusing one generic CATMAT (e.g. `322027`) across items with distant targets is the error to avoid — the single median represents none of them. See `docs/pncp_pesquisa_metodologia.md`.
- **PNCP item quantity is ALWAYS 1** (the quote is unitary), regardless of the process quantity — but in the item's unit **after packaging optimisation**: an item optimised to PCT/100 quotes 1 PCT/100, not 1 UN. `criar_item_pncp` sends `siglaUnidadeFornecimento` = optimised unit and `nomeUnidadeFornecimento` = the packaging text. Sources priced in a different unit are not comparable — the audit records each source's unit and alerts when an enabled one diverges.
- **Never delete a price source** — only disable it with `PUT .../itens-cotacao-fonte/{id}` body `false`.
- **Source selection:** enable 2–3 sources near the target price (`v_mercado × (1 + overprice)`); ≥1 must be governmental (SISRP/SISPP); disable outliers (ratio <0.30 or >3.0). The median should land as **close as possible to the target, either side** (ties: prefer 3 sources, then the tightest combination) — `compor_mediana` has no above/below preference.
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
