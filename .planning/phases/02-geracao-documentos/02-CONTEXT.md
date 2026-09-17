# Fase 2 — Geração de documentos DFD/ETP/TR — Design

**Data:** 2026-09-16 · **Status:** implementado (ver 02-01-SUMMARY.md, que registra os desvios; em especial, o ETP segue a IN 58/2022 art. 9º)
**Requisitos:** DOC-01..DOC-05 (REQUIREMENTS.md) · **Depende de:** Fase 1 (lib) e Fase 1.1

## 1. Objetivo

Transformar conteúdo técnico já redigido em DFD, ETP e TR prontos para o
Compras.gov.br. O resultado precisa estar completo segundo a norma,
formatado de modo uniforme e marcado como RASCUNHO até a revisão do oficial.

## 2. Decisões (tomadas com o usuário em 2026-09-16)

| # | Decisão | Alternativas descartadas |
|---|---------|--------------------------|
| D1 | **Claude redige, o script monta.** A skill `licitacao-publica` escreve o conteúdo num JSON por seção. O script valida e renderiza. O código não chama nenhuma IA. | Modelo com lacunas `[PREENCHER]` (deixa muito trabalho manual); script chamando a API Anthropic (custo, chave, texto que muda a cada execução, difícil de testar) |
| D2 | **Saída principal = blocos de texto por campo** do ETP Digital e do TR do Compras.gov (texto puro), mais o .docx para arquivo e assinatura, mais o Anexo I em .xlsx/.csv | Só .docx; só texto |
| D3 | **Python + python-docx**, num módulo novo testado com pytest | Node + docx (repositório passaria a ter duas linguagens); só regras na skill (sem validação) |
| D4 | Formatação do .docx: **Arial 12**, preto/automático, margens de 2 cm, tabelas sem preenchimento | Calibri (constava por engano em DOC-04) |

## 3. Arquitetura

```
conteudo_<doc>.json  (Claude redige, orientado por references/<doc>.md)
        │
        ▼
skills/licitacao-publica/scripts/docs_processo.py
  ├─ carregar(path)          → dict; JSON inválido = erro com linha
  ├─ validar(doc)            → lista de pendências {nivel: ERRO|AVISO, secao, msg}
  ├─ texto_puro(s)           → saneia símbolos (× → x, ≥ → >=, – → -, aspas curvas → retas,
  │                            marcadores → numeração "1.", "1.1.")
  ├─ blocos_txt(doc)         → <DOC>_campos.txt: um bloco por campo, na ordem do sistema
  ├─ gerar_docx(doc, path)   → <DOC>.docx
  └─ anexo_i(planilha, out)  → TR_AnexoI.xlsx + .csv, lidos da aba PROCESSO do srp_main
CLI:
  python docs_processo.py {dfd|etp|tr} conteudo.json [--planilha SRP.xlsx] [--saida DIR] [--estrito]
```

Unidade isolada: não importa `srp_main` (evita o `sys.exit` no import e o acoplamento).
A leitura da aba PROCESSO usa `openpyxl` pelo cabeçalho das colunas, sem índices fixos.

## 4. Modelo de conteúdo (JSON)

```json
{
  "tipo": "etp",
  "cabecalho": {
    "om": "Centro de Mísseis e Armas Submarinas Almirante Luiz Antonio Pinto de Neves",
    "sigla": "CMASM", "uasg": "744030",
    "processo": "", "item_pca": "", "elaborado_por": "", "data": "",
    "objeto": "Aquisição de ... (SRP)", "modalidade": "Pregão Eletrônico - SRP"
  },
  "secoes": {
    "necessidade": "texto…",
    "previsao_pca": "texto…"
  },
  "itens": [ {"num": 1, "catmat": "150413", "descricao": "...", "un": "UN", "qtd": 10, "valor_unit": 12.5} ]
}
```

- As chaves de `secoes` são **fixas por tipo** e ficam definidas num dicionário `ESTRUTURA` do próprio módulo (ordem, título, obrigatoriedade e base legal).
- Os defaults da OM (UASG, nome, endereço de entrega, foro) vêm de uma constante `CMASM`, a mesma do CLAUDE.md, e só preenchem campos ausentes.
- `itens` é opcional. Quando faltar, o Anexo I vem de `--planilha`.

## 5. Estrutura por documento (fonte: lei; referências da skill a corrigir)

**ETP — Lei 14.133 art. 18 §1º (13 elementos; conferir o artigo correspondente da IN SEGES 58/2022):**
I necessidade · II previsão no PCA · III requisitos da contratação · IV estimativa das quantidades ·
V levantamento de mercado · VI estimativa do valor · VII descrição da solução como um todo ·
VIII justificativa do parcelamento ou não · IX resultados pretendidos · X providências prévias ·
XI contratações correlatas · XII impactos ambientais · XIII posicionamento conclusivo.
Obrigatórios (§2º): I, IV, VI, VIII, XIII → faltou = **ERRO**. Os demais → faltou = **AVISO**
("justificar a ausência", conforme §2º).

> **Achado:** `references/etp.md` lista 10 seções, cita "IN 58/2022 art. 7º" e não tem
> III, VII, IX e X. Nesta fase a referência será corrigida para os 13 elementos.

**TR — Lei 14.133 art. 6º XXIII (a–j) + art. 40 §1º:**
a objeto, quantitativos e prazo · b fundamentação · c solução como um todo · d requisitos ·
e modelo de execução · f modelo de gestão · g medição e pagamento · h seleção do fornecedor ·
i estimativa do valor · j adequação orçamentária. Mais, pelo art. 40 §1º: especificação do produto,
local de entrega e garantia. Seções extras da skill (obrigações das partes e sanções) são opcionais.
A tabela de itens **nunca** entra no corpo: vai sempre para o Anexo I, e o corpo só remete a ele.

**DFD — `references/dfd.md`:** identificação, necessidade, quantidade/período, vínculo com o PCA,
indicação orçamentária, urgência. As assinaturas ficam fora do bloco de texto (são feitas no sistema).

## 6. Regras de validação (`validar`)

| Regra | Nível |
|-------|-------|
| Seção obrigatória ausente ou vazia (menos de 40 caracteres) | ERRO |
| Seção não obrigatória ausente | AVISO |
| Marca citada (lista `MARCAS_CONHECIDAS` + padrão "Ref.:") sem "ou equivalente"/"ou similar" na mesma frase — art. 41, I | ERRO |
| Tabela de itens colada no corpo do TR (linhas com `|` ou tabulação) | ERRO |
| Marcadores `[PREENCHER]`, `TBD`, `XXX` ou `[NUMERO` | AVISO (ERRO com `--estrito`) |
| Valor total do ETP/TR diferente da soma do Anexo I (tolerância de R$ 0,01) | ERRO |
| Símbolos proibidos no texto (normas.md) | corrigidos automaticamente por `texto_puro`, com registro em log |

Com ERRO, o CLI sai com código 1 e **não gera nada**. AVISO gera os arquivos e lista as pendências.

## 7. Saídas

- `<DOC>_campos.txt`: cada bloco começa por `=== <nº> <TÍTULO DO CAMPO> ===`, seguido do texto puro.
  Sem negrito e sem marcadores; parágrafos separados por linha em branco. A primeira linha é
  `RASCUNHO - REVISAR ANTES DE INSERIR NO SISTEMA` (DOC-05).
- `<DOC>.docx`: Arial 12 em todo o documento (estilos Normal e Heading tratados), cor automática,
  margens de 2 cm, cabeçalho "RASCUNHO PARA REVISÃO", tabela de identificação sem sombreamento
  e bloco de assinatura no final.
- `TR_AnexoI.xlsx` / `.csv` (sep `;`, UTF-8 com BOM, para o Excel pt-BR): Item, CATMAT, Descrição,
  Unidade, Quantidade, Valor unitário, Valor total. Dados vindos da aba PROCESSO: coluna V.UNIT.TR
  se estiver preenchida, senão o teto.
  Linha sem valor → ERRO ("item sem preço: pesquisar antes do TR").

## 8. Mudanças na skill (`SKILL.md` e `references/`)

- ETAPA 5: trocar "Calibri 12" por "Arial 12" e descrever o fluxo "redigir JSON → `docs_processo.py` → revisar pendências".
- `references/etp.md`: passar a 13 elementos e corrigir a base legal.
- `references/tr.md`: alinhar a numeração ao art. 6º XXIII.
- Novo `references/conteudo-json.md`: esquema do JSON, com exemplo mínimo por tipo.

## 9. Testes (pytest, sem rede)

- `validar`: cada regra da seção 6 com um caso positivo e um negativo; ETP completo de exemplo
  (a partir de `examples/samples/ETP_SRP_CFTV_REDES_ELETRONICA.md`) dá zero ERRO.
- `texto_puro`: tabela de símbolos; idempotência.
- `blocos_txt`: ordem dos campos, cabeçalho RASCUNHO, ausência de caracteres proibidos.
- `gerar_docx`: reabrir com python-docx e verificar que todo run e estilo é Arial 12, que nenhuma
  célula tem `w:shd` com cor e que o cabeçalho RASCUNHO existe.
- `anexo_i`: planilha gerada por `srp_main.gerar_planilha` (fixture) vira linhas corretas; soma
  confere; item sem valor gera ERRO.
- CLI: ERRO → exit 1 e nenhum arquivo criado.

## 10. Fora de escopo

- Envio automático ao Compras.gov.br (ato do oficial; fica fora por decisão do projeto).
- Mapa de Riscos, edital e minuta de contrato (v2).
- Redação automática por IA dentro do script (D1).
- Conversão para PDF.

## 11. Riscos

- **A ordem dos campos do ETP Digital pode divergir da ordem da lei.** Mitigação: a ordem fica no
  dicionário `ESTRUTURA`, com um só ponto de ajuste; conferir numa tela real antes de fechar a fase.
- **A lista de marcas nunca fica completa.** Mitigação: combinar a lista com o padrão "Ref.:" e
  com palavras em maiúscula seguidas de modelo alfanumérico. Falso positivo vira AVISO se a frase
  já contém "equivalente".
- **python-docx é uma dependência nova.** Mitigação: incluir no comando de instalação do CLAUDE.md;
  o import fica só em `gerar_docx`, então validar e gerar texto funcionam sem ela.
