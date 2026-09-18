# REQUIREMENTS — Pesquisa de Preços 2.0 + Geração de Documentos

**Milestone:** v1
**Aprovado:** 2026-07-06

## v1 Requirements

### Fontes de Preço (PRECO)

- [x] **PRECO-01**: Usuário busca contratações no PNCP por texto livre via `pncp.gov.br/api/search/` (com filtro `tem_resultado` e `tipos_documento`) nas ferramentas browser e CLI, com fallback ao scan `contratacoes/publicacao` atual
- [~] **PRECO-02** (descartado — ver ROADMAP; a NFe é o inciso V da IN 65 e não é priorizada): Usuário obtém preços de notas fiscais via Portal da Transparência (`/api-de-dados/notas-fiscais`, header `chave-api-dados`) como fonte adicional na pesquisa Python
- [x] **PRECO-03**: Usuário consulta situação SICAF de fornecedor de uma fonte de preço (`modulo-fornecedor`, token-free)
- [x] **PRECO-04**: Usuário vê adesões/caronas por item de ARP (`modulo-arp/5_consultarAdesoesItem`) na análise de execução
- [x] **PRECO-05**: Usuário obtém itens + resultados homologados de contratações Lei 14.133 via `modulo-contratacoes` (server-side, sem scan browser)

### Auditoria & Fundação (LIB)

- [x] **LIB-01**: Fontes de preço consumidas via lib Python compartilhada com interface comum (consulta → preços normalizados + metadados de origem), migrando as 4 implementações duplicadas
- [x] **LIB-02**: Trilha de auditoria IN 65/2021: fontes consultadas/habilitadas/desabilitadas com justificativa + mediana, persistida e exportada junto do xlsx
- [x] **LIB-03**: Estatística de mediana composta, parsing de preço BR e consolidação CATMAT cobertas por testes pytest
- [x] **LIB-04**: Skill global obsoleta `~/.claude/skills/licitacao-publica-v2` removida (não concorre com a versão do repo)

### Documentos (DOC)

- [x] **DOC-01**: Usuário gera DFD a partir do pedido processado (regras: `references/dfd.md`)
- [x] **DOC-02**: Usuário gera ETP a partir do pedido processado (regras: `references/etp.md`)
- [x] **DOC-03**: Usuário gera TR com tabela de itens como Anexo I separado (regras: `references/tr.md`)
- [x] **DOC-04**: Cada documento sai em .docx (Arial 12, cor preta/automática, sem cores/preenchimento em tabelas) E markdown/texto limpo para colar no compras.gov
- [x] **DOC-05**: Documentos seguem padrão AGU/INs com descrições por desempenho + "ou equivalente/superior" (art. 41, I) e são marcados como rascunho para revisão do oficial

## v2 Requirements (deferred)

- Mapa de Riscos gerado — não selecionado para v1
- Edital e Contrato administrativo — fase posterior do ciclo
- Consolidação das 7 ferramentas HTML em uma — qualidade, não bloqueia
- MCP server PNCP (base licinexus-mcp) — integração nativa Claude
- Série temporal / tendência de preços — além da mediana de 12 meses

## Out of Scope

- Robôs de lance / ferramentas de fornecedor — usuário é órgão comprador
- Automação do ato final no Compras.gov.br — ato administrativo vinculado ao CPF do oficial; sempre manual
- Busca semântica/IA própria — `api/search` textual cobre a necessidade

## Traceability

<!-- Preenchido pelo roadmap -->

| REQ-ID | Phase |
|--------|-------|
| PRECO-01 | Phase 3 |
| PRECO-02 | Phase 3 |
| PRECO-03 | Phase 3 |
| PRECO-04 | Phase 3 |
| PRECO-05 | Phase 3 |
| LIB-01 | Phase 1 |
| LIB-02 | Phase 3 |
| LIB-03 | Phase 1 |
| LIB-04 | Phase 1 |
| DOC-01 | Phase 2 |
| DOC-02 | Phase 2 |
| DOC-03 | Phase 2 |
| DOC-04 | Phase 2 |
| DOC-05 | Phase 2 |
