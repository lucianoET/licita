# Project Research Summary

**Project:** DEV_Licita — Pesquisa de Preços 2.0 + Geração de Documentos
**Domain:** Automação de licitações públicas brasileiras (Lei 14.133/2021, IN SEGES 65/2021) — lado órgão comprador
**Researched:** 2026-07-06
**Confidence:** HIGH (APIs verificadas ao vivo; codebase mapeado em .planning/codebase/)

## Executive Summary

O projeto é brownfield: já cobre pedido→planilha→pesquisa de preços→PNCP→execução ARP com scripts Python (stdlib + openpyxl/requests) e ferramentas HTML standalone. Este milestone adiciona (1) Pesquisa de Preços 2.0 — novas fontes oficiais e trilha de auditoria IN 65 — e (2) geração automatizada de DFD/ETP/TR em .docx + texto limpo.

Descobertas centrais verificadas ao vivo (06/07/2026): o Painel de Preços foi descontinuado (dados congelados jul/2025); a busca textual oficial `pncp.gov.br/api/search/` FUNCIONA (HTTP 200, CORS `*`, campo `tem_resultado`) e invalida a premissa antiga do projeto de que "busca textual do PNCP é quebrada"; dadosabertos.compras.gov.br expõe 15 módulos/77 endpoints dos quais o projeto usa ~3; a API do Portal da Transparência dá acesso a notas fiscais (a fonte que diferencia o Banco de Preços comercial) com token gratuito.

Risco principal: `api/search` não tem documentação oficial (engenharia reversa do frontend) — mitigar com camada fina de cliente + fallback para o scan atual. Segundo risco: geração de documentos depende de conteúdo LLM + formatação programática; as regras de redação já existem em `references/*.md`, faltando só a ponte pedido-processado → conteúdo → .docx.

## Key Findings

### Recommended Stack

Manter o stack existente — decisão deliberada do projeto (STRUCTURE.md): Python stdlib-first, sem framework.

**Core technologies:**
- Python 3 + `requests`/`urllib` + `openpyxl`: pipeline e planilhas — já dominado, resumível entre sessões
- `python-docx`: geração de .docx (Calibri 12, preto) — novo dep, equivalente Python do `docx` npm que o usuário já usou
- HTML standalone (sem servidor): ferramentas browser — CORS limita a PNCP (`api/search` incluída, CORS `*`) e Anthropic
- Portal da Transparência API (`chave-api-dados`, token grátis): server-side only — NFe e sanções CEIS/CNEP

### Expected Features

**Must have (table stakes):**
- Pesquisa por item com mín. 3 fontes, ≥1 governamental, outliers justificados (IN 65 art. 5º) — sem isso o processo é impugnável
- Trilha de auditoria: quais fontes, habilitadas/desabilitadas, por quê, mediana — persistida junto do xlsx
- DFD/ETP/TR com campos obrigatórios da Lei 14.133 (arts. 18, 40) e linguagem por desempenho + "ou equivalente/superior" (art. 41, I)
- Saída dupla: .docx formal + texto limpo para colar no compras.gov (formatação é descartada lá)

**Should have (competitive):**
- Fonte NFe (Transparência) — nenhuma ferramenta gratuita oferece; é o diferencial do Banco de Preços pago
- `api/search` PNCP com `tem_resultado` — filtra homologados na origem, elimina scan cego
- SICAF/fornecedor (`modulo-fornecedor`) e adesões de ARP (`modulo-arp/5`) token-free

**Defer (v2+):**
- Mapa de Riscos, Edital, Contrato — fases posteriores do ciclo
- Consolidação das 7 ferramentas HTML em uma
- MCP server PNCP (base: licinexus-mcp, github.com/Licinexus/licinexus-mcp)

### Architecture Approach

Extrair lib Python compartilhada de fontes de preço ANTES de adicionar fontes novas — hoje há 4 implementações duplicadas (`srp_main.py`, `precos_abertos.py`, `srp_por_item.py`, `fase1_carpintaria_precos.py`). Cada fonte = módulo com interface comum (consulta → lista de preços normalizada + metadados de origem para auditoria). Geração de docs = conteúdo (LLM guiado por `references/*.md`) + montagem (`python-docx`), separados.

**Major components:**
1. `lib` de fontes de preço — dadosabertos, PNCP api/search, NFe Transparência, SERPRO; normalização + registro de auditoria
2. Composição de mediana + trilha IN 65 — estatística existente de `precos_abertos.py` + persistência de justificativas
3. Gerador de documentos — pedido processado + references → DFD/ETP/TR (.docx + .md)
4. Ferramentas HTML atualizadas — migrar busca para `api/search`

### Critical Pitfalls

1. **`api/search` sem doc oficial** — cliente fino isolado + fallback para scan `contratacoes/publicacao`; monitorar quebras
2. **Regressão da mediana composta** — zero testes hoje (CONCERNS.md); escrever pytest da estatística ANTES de mexer nas fontes
3. **CATMAT hardcoded com colisões** ("camera" casa antes de "camera ptz", 14× preço) — keywords ordenadas por especificidade; `modulo-material/7` disponível para catálogo vivo
4. **`max_paginas=5` silencioso** — dados além da página 5 descartados enviesam mediana; paginar até fim ou logar truncamento
5. **Skill global `licitacao-publica-v2` obsoleta** (~/.claude, maio/2026, sem scripts) — pode ser acionada no lugar da versão do repo; remover
6. **Documento gerado sem revisão humana é risco jurídico** — consenso doutrinário 2025: IA assiste, não assina; saída deve ser rascunho explícito para revisão do oficial

## Implications for Roadmap

Based on research, suggested phase structure (granularity: coarse, 3-5 fases):

### Phase 1: Fundação — lib de fontes + testes
**Rationale:** 4 implementações duplicadas multiplicariam cada fonte nova; estatística sem testes é o maior risco de regressão
**Delivers:** lib compartilhada (fontes existentes migradas), pytest da mediana/estatística/parsing BR, remoção da skill v2 global
**Avoids:** pitfalls 2 e 5

### Phase 2: Pesquisa de Preços 2.0 — fontes novas + auditoria
**Rationale:** depende da lib da fase 1; núcleo do Core Value
**Delivers:** cliente `api/search` PNCP (com fallback), fonte NFe Transparência, `modulo-fornecedor` + `modulo-arp/5` + `modulo-contratacoes`, trilha de auditoria IN 65 exportada com o xlsx
**Addresses:** must-haves de auditoria + diferenciais NFe/api-search
**Avoids:** pitfalls 1 e 4

### Phase 3: Geração de documentos DFD/ETP/TR
**Rationale:** independente da pesquisa (pode paralelizar com fase 2 após fase 1); usa references existentes
**Delivers:** pedido processado → DFD/ETP/TR em .docx (Calibri 12, preto, Anexo I separado) + markdown limpo; integração no playbook da skill
**Avoids:** pitfall 6 (saída marcada como rascunho para revisão)

### Phase 4: Ferramentas browser + integração final
**Rationale:** consome cliente api/search da fase 2; fecha o ciclo ponta a ponta
**Delivers:** `pncp_price_lookup`/`pncp_carona_finder` migradas para api/search com `tem_resultado`; skill playbook atualizado com fluxo completo novo

### Phase Ordering Rationale

- Lib antes de fontes: evita implementar NFe/api-search 4 vezes
- Testes antes de refatorar: estatística de mediana é o coração legal do sistema
- Docs (fase 3) só depende do parser de pedido existente — paralelizável com fase 2
- HTML por último: consome o cliente estabilizado da fase 2

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 2:** formato de resposta da `api/search` (sem doc oficial — capturar amostras reais); esquema exato de `/api-de-dados/notas-fiscais` (filtros por órgão/material)
- **Phase 3:** estrutura mínima obrigatória de DFD/ETP/TR conforme compras.gov (campos do sistema onde o texto será colado)

Phases with standard patterns (skip research-phase):
- **Phase 1:** refatoração interna + pytest — padrões estabelecidos, codebase mapeado
- **Phase 4:** migração de chamada de API em HTML existente

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | Stack existente mantido; python-docx é o único dep novo |
| Features | HIGH | IN 65/Lei 14.133 são requisitos legais explícitos; mercado verificado |
| Architecture | HIGH | Codebase mapeado; duplicação documentada em CONCERNS.md |
| Pitfalls | MEDIUM | api/search sem doc oficial; NFe schema não testado ainda |

**Overall confidence:** HIGH

### Gaps to Address

- Formato/limites da `api/search` (rate limit? paginação máxima?) — capturar durante planning da fase 2
- Cobertura da fonte NFe para materiais típicos do CMASM (eletrônica/CFTV) — validar com consultas reais antes de comprometer a fonte no fluxo
- Token Portal Transparência — usuário precisa cadastrar (gratuito) antes da fase 2

## Sources

### Primary (HIGH confidence)
- https://pncp.gov.br/api/search/?q=... — testada ao vivo 06/07/2026, HTTP 200, CORS `*`
- OpenAPI specs baixados: dadosabertos.compras.gov.br (15 módulos/77 endpoints), contratos.comprasnet.gov.br/api/docs, api.portaldatransparencia.gov.br/swagger-ui
- https://www.gov.br/compras/pt-br/acesso-a-informacao/comunicados/2025/no-30-25 — descontinuação Painel de Preços
- `.planning/codebase/*.md` e `docs/apis_governo.md` — estado interno

### Secondary (MEDIUM confidence)
- https://backend.transparencia.org.br/wp-content/uploads/2025/09/portalnacionaldecontratacoespublicas_recomendacoesedesafiostecnicos.pdf — api/search sem doc oficial
- Mercado: bancodeprecos.com.br, fontedeprecos.com.br, iaeconect.com.br (gera DFD/ETP/TR com IA), effecti.com.br, conlicitacao.com.br
- https://www.serpro.gov.br/menu/noticias/noticias-2026/integra-compras — API comercial SERPRO
- https://github.com/Licinexus/licinexus-mcp — MCP server PNCP open-source

### Tertiary (LOW confidence)
- Doutrina 2025 sobre IA em ETP/TR (licitacaoecontrato.com.br, apostila EGOV-DF) — consenso "IA assiste, humano assina"

---
*Research completed: 2026-07-06*
*Ready for roadmap: yes*
