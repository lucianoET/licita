# Referência: conteúdo JSON dos documentos (DFD, ETP, TR)

O Claude **redige** o texto técnico; `scripts/docs_processo.py` **valida e monta**.
Nada é gerado se houver ERRO. Saídas: `<TIPO>_campos.txt` (um bloco por campo, texto puro,
para colar no Compras.gov), `<TIPO>.docx` (Arial 12, rascunho) e, no TR, `TR_AnexoI.xlsx/.csv`.

```bash
python scripts/docs_processo.py dfd conteudo_dfd.json
python scripts/docs_processo.py etp conteudo_etp.json [--planilha SRP.xlsx] [--estrito]
python scripts/docs_processo.py tr  conteudo_tr.json  --planilha output/SRP_PROCESSO.xlsx
```

Exemplos completos: `examples/conteudo_etp_exemplo.json`, `examples/conteudo_tr_exemplo.json`.

## Formato

```json
{
  "tipo": "etp",
  "cabecalho": {
    "objeto": "Registro de preços para ...",
    "modalidade": "Pregão Eletrônico - Sistema de Registro de Preços",
    "processo": "", "item_pca": "", "elaborado_por": "", "data": ""
  },
  "valor_total": 1240.00,
  "secoes": { "necessidade": "texto...", "...": "..." },
  "itens": [
    {"num": 1, "catmat": "150411", "descricao": "...", "un": "UN", "qtd": 50, "valor_unit": 8.90}
  ]
}
```

- `cabecalho`: campos vazios são omitidos e recebem os defaults da OM (nome, sigla, UASG 744030,
  cidade). Marcadores como `[NUMERO DO PROCESSO]` geram AVISO (ERRO com `--estrito`).
- `valor_total`: conferido com a soma de `qtd x valor_unit` (unitário arredondado a 2 casas).
- `itens`: opcional no DFD/ETP; obrigatório no TR (ou `--planilha`, que lê a aba PROCESSO do
  `srp_main.py`: V.UNIT.TR > MED.PNCP > TETO). Com `--planilha`, os itens do JSON são ignorados
  (AVISO) e `valor_total` é conferido contra a planilha. Item sem preço = ERRO.
- `secoes`: chave desconhecida = ERRO. Parágrafos separados por linha em branco. Sem tabelas,
  sem negrito, sem marcadores do Word; símbolos (× ≥ – etc.) são convertidos automaticamente.
- Marca ou "Ref.:" sem "ou equivalente/similar/superior" na mesma frase = ERRO (art. 41, I).
- Campo acima de ~4.000 caracteres = AVISO (limite do sistema).

## Chaves por documento

### DFD — Decreto nº 10.947/2022, art. 8º (todas obrigatórias)

| Nº | Chave | Conteúdo |
|----|-------|----------|
| 1 | `necessidade` | justificativa da necessidade da contratação |
| 2 | `objeto` | descrição sucinta do objeto |
| 3 | `quantidade` | quantidade a ser contratada (expectativa de consumo anual) |
| 4 | `valor` | estimativa preliminar do valor |
| 5 | `data_pretendida` | data pretendida para a conclusão da contratação |
| 6 | `prioridade` | Baixo, Médio ou Alto (pode ter complemento: "Alto - risco operacional") |
| 7 | `vinculacao` | vinculação/dependência com outro DFD ("Não há" é válido) |
| 8 | `area_requisitante` | área requisitante e responsável |

### ETP — campos do ETP Digital (IN SEGES/ME nº 58/2022, art. 9º)

Numeração igual à da tela (o campo 1, "Informações Básicas", é do sistema; o conteúdo começa no 2).
Obrigatórias: `necessidade`, `quantidades`, `valor`, `parcelamento`, `viabilidade`.

| Nº | Chave | Nº | Chave |
|----|-------|----|-------|
| 2 | `necessidade` | 9 | `parcelamento` |
| 3 | `area_requisitante` | 10 | `correlatas` |
| 4 | `requisitos` | 11 | `pca` |
| 5 | `levantamento_mercado` | 12 | `resultados` (benefícios) |
| 6 | `solucao` | 13 | `providencias` |
| 7 | `quantidades` | 14 | `impactos_ambientais` |
| 8 | `valor` | 15 | `viabilidade` |

Detalhes de redação: `etp.md`.

### TR — modelo CGU/AGU de Aquisições (DEZ/2025); Lei 14.133/2021, art. 6º, XXIII, e art. 40, §1º

Ordem e títulos conferidos contra TR real assinado (`examples/samples/TR744030_000046_2026_assinado.pdf`),
que é o que o TR Digital imprime. **Todas as 12 são obrigatórias** — o modelo imprime todas.

| Nº | Chave | Conteúdo (alínea do art. 6º, XXIII entre parênteses) |
|----|-------|------------------------------------------------------|
| 1 | `objeto` | CONDIÇÕES GERAIS DA CONTRATAÇÃO (a: objeto, natureza, quantitativos, prazo). O sistema insere a tabela de itens no 1.1 a partir dos itens da contratação |
| 2 | `fundamentacao` | FUNDAMENTAÇÃO E DESCRIÇÃO DA NECESSIDADE DA CONTRATAÇÃO (b: remissão ao ETP) |
| 3 | `solucao` | DESCRIÇÃO DA SOLUÇÃO COMO UM TODO CONSIDERADO O CICLO DE VIDA DO OBJETO (c) |
| 4 | `requisitos` | REQUISITOS DA CONTRATAÇÃO (d; art. 40, §1º, I). Subtítulos do modelo: sustentabilidade, garantia da contratação (arts. 96+) |
| 5 | `execucao` | MODELO DE EXECUÇÃO DO OBJETO (e; art. 40, §1º, II). Subtítulos: condições de entrega, **garantia/manutenção/assistência técnica**, recebimento |
| 6 | `gestao` | MODELO DE GESTÃO DO CONTRATO (f). Subtítulos: fiscalização técnica e administrativa, gestor |
| 7 | `sancoes` | INFRAÇÕES E SANÇÕES ADMINISTRATIVAS (arts. 155 a 163) |
| 8 | `pagamento` | CRITÉRIOS DE MEDIÇÃO E DE PAGAMENTO (g) |
| 9 | `selecao` | FORMA E CRITÉRIOS DE SELEÇÃO DO FORNECEDOR E FORMA DE FORNECIMENTO (h) |
| 10 | `valor` | ESTIMATIVAS DO VALOR DA CONTRATAÇÃO (i — detalhe no Anexo I) |
| 11 | `orcamento` | ADEQUAÇÃO ORÇAMENTÁRIA (j; SRP: exigida só na contratação) |
| 12 | `disposicoes` | DISPOSIÇÕES FINAIS (classificação de sigilo das informações, casos omissos) |

Não existem as chaves `garantia` e `obrigacoes`: garantia/manutenção entra em `execucao` e as
obrigações das partes ficam no anexo (minuta de ata/contrato ou instrumento substitutivo do
art. 95), não no corpo do TR. Usar a chave antiga gera ERRO dizendo para onde o texto vai.

A tabela de itens **nunca** vai no corpo do TR: o gerador cria o Anexo I e a seção "ANEXOS" remete a ele.
Detalhes de redação: `tr.md`.
