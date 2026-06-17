**Purpose & context**

Luciano de Almeida Ferreira is a Navy officer (1º Ten RM2-EN) working at CMASM (Centro de Mísseis e Armas Submarinas da Marinha), UASG 744030, São Gonçalo/RJ, in the Esquadrão de Tecnologia (ET). Luciano manages public procurement processes under Lei 14.133/2021, handling SRP (Sistema de Registro de Preços) licitações and dispensa de licitação processes covering electronics, CFTV, networking, fiber optics, IoT, agricultural/cutting equipment, refrigeration, and maintenance materials. Key colleagues include Viviane Pinto Alves Ribeiro (technical responsible) and Mauricio Linhares Galvao (support). Success means legally compliant, well-documented procurement packages with accurate price research and ready-to-submit materials for Compras.gov.br and PNCP.

**Current state**

Active procurement tracks include:

- **SRP for ET materials** (169+ items): Covers CFTV, networks, fiber optics, electronics repair, IoT/ESP32, 3D printing, and consumables. Core spreadsheet (SRP_ET_CFTV_r01.xlsx, 11 category tabs) has been unified into "Relatório dos Itens Licitados" format. Price research via SERPRO Compras.gov.br API (cotação 1187422/pesquisa 196/2026) is ongoing, with batch Python automation developed for multi-session token workflows.
- **Carpentry/painting/consumables SRP** (172 items): ETP and TR documents generated; PNCP price research initiated (cotação 1192104); partial item insertion completed before token expiration; full automation script (fase2_completa.py) prepared for next session.
- **PNCP "carona" (adhesion) tool**: A single-page HTML application for finding ARP adhesion opportunities on PNCP, with streaming flat-table results, keyword highlighting, CSV export, sortable columns, and filter chips. Architecture confirmed as client-side filtering only (PNCP API text search is nonfunctional for unauthenticated requests).
- **Agricultural equipment maintenance management**: HTML app (CMASM_Gestao_v2.html) with 28 individual machine unit records, hourmeters, usage logs, and maintenance tracking for the full fleet.

**On the horizon**

- Completing SERPRO API price research for remaining items across both SRP processes (limited by 10-minute Bearer token sessions)
- Refining CATMAT codes per item type in Compras.gov.br UI (current broad CATMAT 322027 produces statistically unreliable medianas)
- Finalizing and submitting procurement packages to PNCP
- Potential further iterations of the SRP licitação HTML webapp (srp_licitacao_v5.html)

**Key learnings & principles**

- **PNCP public API text search is broken for unauthenticated access**: The `q`/`termo` parameters on `/api/consulta/v1/contratacoes/publicacao` silently return the full dataset regardless of input. All filtering must be done client-side after paginated fetching.
- **PNCP items endpoint returns a flat array**, not a paginated dict — always check `Array.isArray(raw)` before falling back to `raw.data`.
- **Homologated prices require a separate call** per item to `/itens/{numeroItem}/resultados`; they are not included in the items response.
- **`possibilidadeAdesao` is null ~99% of records** and cannot be used as a reliable ARP filter.
- **SERPRO API critical behaviors**: Token must be passed as `?access_token=` query parameter (Authorization header blocked by proxy); `body: false` must be sent as literal bytes, not JSON-encoded; always use `quantidade: 1` in item creation regardless of actual process quantity; never DELETE price sources — only PUT `true`/`false` to enable/disable; mediana is available from `GET /v1/itens-cotacao/{id}` directly, not `/consolidacoes`.
- **CATMAT is too broad at the category level** (e.g., 322027 for all electronics) — per-item CATMAT refinement is needed for meaningful price discrimination.
- **Brand/model specificity is legally supported** under Art. 41, §1º of Lei 14.133/2021 for compatibility justification in operational systems.
- **Pricing methodology**: 30% above market median is standard; 40–50% for low-competition items; two sources near the median are preferred over three for median control; item similarity under IN SEGES 65/2021 is interpreted broadly (same price range, transport, and market availability).
- **Price research is an administrative act** tied to the officer's CPF — cannot be fully automated externally; Luciano must execute final Compras.gov.br actions with his credentials.
- **Document generation**: Node.js + `docx` npm package used for .docx output; ODS generation via Python/odfpy (preferred over CDN-based XLSX when files are opened locally due to browser CSP restrictions).

**Approach & patterns**

- Works in iterative multi-session sprints, frequently constrained by 10-minute SERPRO Bearer token windows; scripts are designed for resumable batch execution
- Prefers direct, concise responses — explicitly dislikes over-analysis or verbose explanations
- Provides live corrections mid-session and expects Claude to integrate them immediately without re-explaining rationale
- Uploads source ODS/XLSX files as reference inputs and expects Claude to read and reconcile them before generating outputs
- Standard deliverable set per procurement: unified items spreadsheet → mapa comparativo → ETP → TR → technical specification (Especificação Técnica) → DOCX formatted output
- Uses Brazilian public procurement terminology throughout (TR, SRP, ARP, ETP, CATSER, CATMAT, UASG, dispensa, pregão eletrônico, fiscalização, ordenador)

**Tools & resources**

- **APIs**: SERPRO Pesquisa de Preços (`pesqpreco.estaleiro.serpro.gov.br`), PNCP public API (`pncp.gov.br/api`)
- **Platforms**: Compras.gov.br (authenticated price research), PNCP (contract publication and ARP search)
- **File formats**: ODS (odfpy), XLSX (Python/openpyxl or JS), DOCX (Node.js `docx` package)
- **Languages/tools**: Python (threading, requests), JavaScript/HTML (single-page apps), Node.js
- **Legal framework**: Lei 14.133/2021, IN SEGES/ME 65/2021, NR-10, NR-35, ABNT NBR 16.401, CONAMA 382/2006, ANP Resolution 808/2019