---
phase: 02-geracao-documentos
plan: 01
status: complete
completed: 2026-09-17
requirements: [DOC-01, DOC-02, DOC-03, DOC-04, DOC-05]
tests: 56 -> 145 (89 novos)
---

# Fase 2 / Plano 01 — Geração de DFD/ETP/TR — SUMMARY

## Entregue

- `skills/licitacao-publica/scripts/docs_processo.py`: `validar`, `texto_puro`, `blocos_txt`,
  `gerar_docx`, `ler_planilha`, `anexo_i`, `total_itens` e o CLI `main`.
- Exemplos válidos: `examples/conteudo_etp_exemplo.json` e `examples/conteudo_tr_exemplo.json`.
- Skill: ETAPA 5 reescrita (redigir JSON, validar, gerar); `references/conteudo-json.md` novo;
  `etp.md` com os 13 elementos da IN 58/2022 e as exceções do art. 14; `dfd.md` e `tr.md` com a
  correspondência das chaves; Calibri trocada por Arial em toda a skill.
- Testes: `test_docs_validar` (27), `test_docs_texto` (28), `test_docs_docx` (11),
  `test_docs_anexo` (6), `test_docs_cli` (17).

## Commits

35f2a63 T1 validar · 0ed1907 T2/T3 texto · 3e9af9c T4 docx · 2a6dade T5 Anexo I ·
7a667a3 T6 CLI · 5734746 T7 skill · 10a58c6 ajustes da verificação

## Desvios do design (02-CONTEXT.md)

1. **Ordem do ETP:** segue a IN SEGES/ME 58/2022, art. 9º (a mesma do ETP Digital), e não a ordem
   da Lei, art. 18, que o design listava. Os obrigatórios são os incisos I, V, VI, VII e XIII da IN,
   equivalentes aos I, IV, VI, VIII e XIII da Lei.
2. **DFD:** a base é o Decreto 10.947/**2022**, art. 8º (8 campos do PGC), e não "2023".
3. **Arredondamento:** o preço unitário é arredondado a 2 casas (meio para cima) antes de multiplicar,
   para o total bater com a tabela.
4. **`--planilha` prevalece** sobre os itens do JSON, com AVISO. Achado na verificação manual:
   antes, a planilha era ignorada sem aviso.
5. **Anexo I** configurado para impressão: paisagem, 1 página de largura, total mesclado.
6. **Referência antiga do ETP** dizia que ele é exigido acima de certos valores. Isso é falso:
   substituído pelo art. 14 da IN 58/2022 (facultado no art. 75, I, II, VII e VIII; dispensado no
   art. 75, III, e nas prorrogações).

## Verificação

- `pytest`: 145 testes verdes. `build.sh` inclui `docs_processo.py` e `conteudo-json.md` no `.skill`.
- CLI com os exemplos gera ETP (txt e docx) e TR (txt, docx, xlsx e csv). Com a planilha do
  `pedido_exemplo`, o TR é bloqueado porque o item 4 está sem preço (comportamento esperado).
- Renderização pelo LibreOffice (conferida visualmente): cabeçalho RASCUNHO, identificação sem
  sombreamento, seções numeradas, Anexo I legível em A4 paisagem.

## Pendências (não bloqueiam)

- Conferir numa tela real do ETP Digital e do TR Digital se os títulos e a ordem batem;
  o ajuste, se preciso, é só em `ESTRUTURA`.
- `MARCAS_CONHECIDAS` é uma lista mínima: ampliar conforme os processos.
- A planilha do `srp_main` ainda usa Calibri e fonte de alerta vermelha (fora do escopo desta fase).
