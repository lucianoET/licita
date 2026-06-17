# KPIs de Execução de ARP

## Definições

### Execução Financeira (%)
```
Exec.Fin. = Valor Total Empenhado / Valor Total Homologado × 100
```
- **Valor Total Empenhado** = Σ (qtd_empenhada_i × vlr_unitario_i)
- **Valor Total Homologado** = Σ valorTotal_homologado_i (PNCP)
- Referência: ARP nova (< 3 meses) < 10% é normal; > 80% indica necessidade de renovação ou nova licitação

### Execução Física (%)
```
Exec.Fis. = Σ qtd_empenhada / Σ qtd_autorizada × 100
```
- Complementar à financeira; diferenças grandes indicam itens de alto valor não movimentados

### Saldo Disponível
```
Saldo = Valor Homologado − Valor Empenhado
```
- Representa o quanto ainda pode ser adquirido sem nova licitação dentro da vigência

### Economia sobre o Estimado
```
Economia = (Valor Estimado − Valor Homologado) / Valor Estimado × 100
```
- Calculada na fase de pregão; indica eficiência do certame
- CMASM histórico: 30–40% de economia em ferramentas/materiais gerais

### % do Total Pago por Fornecedor
```
% Forn. = Valor Pago (fornecedor) / Valor Total Empenhado × 100
```
- Identifica concentração de fornecimento; >40% em um único fornecedor merece atenção

---

## Classificação de Execução

| Faixa (Exec. Fin.) | Classificação | Ação recomendada |
|---|---|---|
| 0–10% | Início de execução | Normal se ARP < 3 meses |
| 10–50% | Execução regular | Monitorar cronograma |
| 50–80% | Execução avançada | Planejar renovação ou nova licitação |
| 80–95% | Execução crítica | Iniciar processo licitatório imediato |
| > 95% | Esgotamento | ARP praticamente consumida |

---

## Alertas Automáticos a Gerar na Planilha

```python
alertas = []

# Vigência < 60 dias e saldo > 20%
if dias_vigencia < 60 and exec_fin < 0.80:
    alertas.append(f'⚠ ARP vence em {dias_vigencia}d com {(1-exec_fin)*100:.0f}% de saldo')

# Item com saldo zero (esgotado)
itens_esgotados = [i for i in itens if (i.get('qtd_saldo') or 0) == 0]
if itens_esgotados:
    alertas.append(f'⛔ {len(itens_esgotados)} itens esgotados na ARP')

# Fornecedor com > 50% do valor total
for forn, info in fornecedores.items():
    if info['pago'] / total_pago > 0.50:
        alertas.append(f'📊 Concentração: {forn} = {info["pago"]/total_pago*100:.0f}% do total pago')

# Itens sem nenhum empenho (exec = 0%)
itens_zerados = [i for i in itens if i.get('qtd_empenhada') == 0]
if len(itens_zerados) > len(itens) * 0.5:
    alertas.append(f'ℹ {len(itens_zerados)} itens ainda sem empenho ({len(itens_zerados)/len(itens)*100:.0f}%)')
```

---

## Métricas Adicionais (se solicitadas)

### Prazo médio entre ATAs e primeiros empenhos
- Indica eficiência operacional da OM após a assinatura das ATAs

### Distribuição de empenhos por mês
- Requer dados temporais (não disponíveis no Contratos.gov.br sem auth elevado)
- Disponível via SIAFI/Portal da Transparência (API key completa)

### Índice de Itens Críticos
```
Críticos = itens com saldo < 20% da qtd_autorizada
```
- Sinaliza itens que precisam de reposição ou renovação de ARP prioritária
