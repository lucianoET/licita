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

### ETP — IN SEGES/ME nº 58/2022, art. 9º (obrigatórias: 1, 5, 6, 7, 13)

| Nº | Chave | Nº | Chave |
|----|-------|----|-------|
| 1 | `necessidade` | 8 | `correlatas` |
| 2 | `requisitos` | 9 | `pca` |
| 3 | `levantamento_mercado` | 10 | `resultados` |
| 4 | `solucao` | 11 | `providencias` |
| 5 | `quantidades` | 12 | `impactos_ambientais` |
| 6 | `valor` | 13 | `viabilidade` |
| 7 | `parcelamento` | | |

Detalhes de redação: `etp.md`.

### TR — Lei nº 14.133/2021, art. 6º, XXIII, "a" a "j" (obrigatórias: 1 a 10) e art. 40, §1º

| Nº | Chave | Alínea / conteúdo |
|----|-------|-------------------|
| 1 | `objeto` | a) objeto, natureza, quantitativos, prazo e prorrogação |
| 2 | `fundamentacao` | b) fundamentação (remissão ao ETP) |
| 3 | `solucao` | c) solução como um todo, ciclo de vida |
| 4 | `requisitos` | d) requisitos; art. 40, §1º, I (especificação por desempenho) |
| 5 | `execucao` | e) modelo de execução; art. 40, §1º, II (local de entrega, recebimento) |
| 6 | `gestao` | f) modelo de gestão (gestor, fiscais) |
| 7 | `pagamento` | g) medição e pagamento |
| 8 | `selecao` | h) forma e critérios de seleção do fornecedor, habilitação |
| 9 | `valor` | i) estimativa do valor (detalhe no Anexo I) |
| 10 | `orcamento` | j) adequação orçamentária (SRP: exigida só na contratação) |
| 11 | `garantia` | art. 40, §1º, III — garantia, manutenção, assistência (quando couber) |
| 12 | `obrigacoes` | obrigações da contratante e da contratada |
| 13 | `sancoes` | sanções administrativas (arts. 155 a 163) |

A tabela de itens **nunca** vai no corpo do TR: o gerador cria o Anexo I e a seção "ANEXOS" remete a ele.
Detalhes de redação: `tr.md`.
