# Planilha de Execução de ARP — Estrutura e Fórmulas

## Abas Obrigatórias

### Aba 1 — "Execução por Item"

Colunas na ordem:

| # | Coluna | Fonte | Observação |
|---|--------|-------|------------|
| A | Item | PNCP | Número sequencial |
| B | Descrição | PNCP | `descricao` |
| C | Unid. | PNCP | `unidadeMedida` |
| D | Qtd. Homologada | PNCP | `quantidade` do resultado |
| E | V.Hom.Unit.(R$) | PNCP | `valorUnitarioHomologado` |
| F | V.Hom.Total(R$) | PNCP | `valorTotal` homologado |
| G | Qtd. Autorizada | Contratos.gov.br | Tabela Unidades Participantes |
| H | Qtd. Empenhada | Contratos.gov.br | Tabela Fornecedores Homologados col 4 |
| I | Qtd. Saldo | Contratos.gov.br | Tabela Unidades Participantes |
| J | V.Unit.Negoc.(R$) | Contratos.gov.br | Tabela Fornecedores Homologados col 2 |
| K | V.Total Pago(R$) | Calculado | `= H × J` (NÃO usar coluna "Vlr. Negociado") |
| L | % Exec. Qtd. | Calculado | `= H / G` |
| M | % Exec. Valor | Calculado | `= K / F` |
| N | CNPJ Vencedor | PNCP | Formatado: XX.XXX.XXX/XXXX-XX |
| O | Fornecedor Vencedor | PNCP | `nomeRazaoSocialFornecedor` |
| P | Marca | PNCP / CSV | `marca` se disponível |

**Linha de totais:**
```
D_total = 241 (ou N itens)
F_total = Σ F  (valor homologado)
G_total = Σ G  (qtd autorizada)
H_total = Σ H  (qtd empenhada)
I_total = Σ I  (saldo qtd)
K_total = Σ K  (valor pago total)
L_total = H_total / G_total
M_total = K_total / F_total
```

**Cores sugeridas:**
- Verde (`D6F0D6`): % exec ≥ 50%
- Laranja (`FFF3CD`): dado indisponível (N/D, erro 500)
- Sem fill: % exec < 50% ou zero

### Aba 2 — "Execução por Fornecedor"

Colunas:

| # | Coluna | Cálculo |
|---|--------|---------|
| A | Rank | Ordenado por V.Pago desc |
| B | CNPJ | Formatado |
| C | Fornecedor | |
| D | Qtd. Itens | COUNT por fornecedor |
| E | V.Homolog.(R$) | Σ F por fornecedor |
| F | V.Pago(R$) | Σ K por fornecedor |
| G | % Exec. | F/E por fornecedor |
| H | % do Total Pago | F/K_total |

### Aba 3 — "Painel Executivo"

Seções obrigatórias:

```
IDENTIFICAÇÃO
  Órgão, UASG, CNPJ, Pregão, Homologação, ATAs, Vigência, Data extração

EXECUÇÃO FINANCEIRA
  Valor Total Estimado        (PNCP, soma valor_estimado_total)
  Valor Total Homologado SRP  (PNCP, soma valorTotal homologado)
  Valor Total Empenhado/Pago  (Contratos.gov.br, Σ qtd_emp × vlr_unit)
  Saldo disponível na ARP     (Homologado − Pago)
  Execução financeira %       (Pago / Homologado)
  Economia s/ estimativa R$   (Estimado − Homologado)
  Economia s/ estimativa %    (Economia / Estimado)

EXECUÇÃO FÍSICA
  Total de itens
  Itens com empenho > 0
  Itens com empenho = 0
  Itens sem dado (N/D)
  Qtd. total autorizada
  Qtd. total empenhada
  Qtd. saldo remanescente
  Execução física %
  Fornecedores vencedores

TOP 5 FORNECEDORES (por valor pago)
  Rank, Fornecedor, V.Homologado, V.Pago
```

---

## Estilos (openpyxl)

```python
NAVY   = '1B2A4A'  # cabeçalhos e totais
GOLD   = 'C8A84B'  # sub-cabeçalhos do painel
LIGHT  = 'EEF2F7'  # linhas alternadas
WHITE  = 'FFFFFF'  # linhas padrão
GREEN  = 'D6F0D6'  # bem executado
ORANGE = 'FFF3CD'  # dado indisponível / atenção
RED_BG = 'FAE0E0'  # economia negativa
BORDER = 'C0C8D8'  # bordas

FMT_BRL = 'R$ #,##0.00'
FMT_PCT = '0.0%'
FMT_QTD = '#,##0.00'
FONTE   = 'Arial'
TAMANHO_DADO = 9
TAMANHO_HEADER = 10
```

---

## Nota sobre Dados Indisponíveis

Itens com erro 500 no Contratos.gov.br:
- Preencher `vlr_unitario` com `valor_homologado_unit` do PNCP
- Marcar `qtd_empenhada = None` e exibir `⚠ N/D` na célula
- **NÃO** incluir esses itens no total empenhado
- Registrar no rodapé do painel quantos itens estão N/D

---

## Fórmula de Validação Cruzada

Após coletar dados do Contratos.gov.br, validar:

```python
# qtd_autorizada deve ser ≈ qtd_homologada (PNCP)
# Tolerância: ±1 (pode diferir por arredondamento ou cancelamento parcial)
assert abs(qtd_autorizada - qtd_homologada) <= 1

# qtd_empenhada ≤ qtd_autorizada (nunca pode ultrapassar)
assert (qtd_empenhada or 0) <= (qtd_autorizada or 9999)

# Saldo = Autorizada − Empenhada
assert abs(qtd_saldo - (qtd_autorizada - qtd_empenhada)) < 0.01
```
