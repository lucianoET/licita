# Referência: Checklist de Conformidade — Documentação Licitatória

Usar este checklist antes de submeter qualquer documento ao pregoeiro, DLCA ou
controle interno. Executar automaticamente ao concluir ETP, TR ou planilha.

---

## Checklist geral (todos os documentos)

### Formalidade
- [ ] Cabeçalho com identificação do órgão, UASG e processo
- [ ] Data de elaboração
- [ ] Identificação do responsável técnico (nome, função, matrícula)
- [ ] Numeração de seções sequencial e consistente
- [ ] Ausência de espaços em branco não preenchidos (sem "[preencher]" residual)

### Conformidade legal
- [ ] Base legal citada na primeira menção de cada obrigação
- [ ] Sem exigências que restrinjam indevidamente a competitividade
- [ ] Critérios de habilitação proporcionais ao objeto (Súmula 272 TCU)
- [ ] Sem especificação por marca exclusiva sem "ou equivalente" (art. 41, I)
- [ ] Parcelamento ou não-parcelamento justificado (art. 40)

### Estimativa de preços
- [ ] Mínimo 3 fontes de pesquisa por item de valor relevante
- [ ] Metodologia de apuração do valor estimado documentada (mediana)
- [ ] Valores atualizados (pesquisa < 6 meses)
- [ ] Sem itens com "A COTAR" sem prazo para pesquisa

### Formatação para compras.gov
- [ ] Sem tabelas complexas (apenas tabelas simples de 2–3 colunas)
- [ ] Sem negrito decorativo; negrito apenas para títulos de seção
- [ ] Sem cores, preenchimentos ou formatações especiais
- [ ] Sem caracteres especiais problemáticos (→, ●, ±, use >=, -, +/-)
- [ ] Fonte Arial 12, cor automática (docs_processo.py já aplica)
- [ ] Parágrafos separados por linha em branco

---

## Checklist específico ETP

- [ ] Vinculação ao PCA com número do item
- [ ] Mínimo 2 alternativas de solução analisadas
- [ ] Contratações correlatas identificadas
- [ ] Impacto ambiental avaliado
- [ ] Declaração de viabilidade assinada
- [ ] Referência ao número do item no PCA

---

## Checklist específico TR

- [ ] CATMAT/CATSER de cada item do objeto
- [ ] Especificações por desempenho (não por marca exclusiva)
- [ ] Prazo de entrega definido (dias corridos ou úteis)
- [ ] Prazo de garantia definido
- [ ] Obrigações do contratado listadas (mínimo 5 itens)
- [ ] Obrigações da contratante listadas (mínimo 3 itens)
- [ ] Escala de sanções com percentuais (art. 156)
- [ ] Critério de julgamento declarado (menor preço / técnica e preço)
- [ ] Preço máximo unitário e global declarados
- [ ] Fiscal técnico e gestor de contrato identificados
- [ ] Para SRP: prazo de validade da ata (12 meses) informado
- [ ] Para SRP: alerta de não-obrigatoriedade de compra integral

---

## Checklist específico Planilha SRP

- [ ] Aba ÍNDICE com resumo por categoria
- [ ] Nível de qualidade (BÁSICO/INTERMEDIÁRIO/PREMIUM) por item
- [ ] Fórmula total = quantidade × valor unitário (sem erros #REF #DIV/0)
- [ ] Subtotais por categoria corretos
- [ ] Total geral correto
- [ ] CATMAT preenchido ou marcado como provisório
- [ ] Coluna de observações com justificativas técnicas

---

## Alertas críticos — se qualquer item abaixo for identificado, PARAR e alertar

| Situação | Alerta | Dispositivo legal |
|----------|--------|------------------|
| Marca única sem "ou equivalente" | CRÍTICO — pode anular o processo | Art. 41, I, Lei 14.133/2021 |
| Capital social exigido > 10% do valor | CRÍTICO — restritivo | Art. 69, III, Lei 14.133/2021 |
| Atestado com parcela > 50% do objeto | ATENÇÃO — verificar proporcionalidade | Súmula 272 TCU |
| Prazo de entrega < 5 dias sem justificativa | ATENÇÃO — pode restringir | Jurisprudência TCU |
| Pesquisa de preços com < 3 fontes | ATENÇÃO — risco de impugnação | IN SEGES/ME 65/2021 |
| Parcelamento não justificado | ATENÇÃO — obrigação legal | Art. 40, caput, Lei 14.133/2021 |
| Objeto com características de obra sem projeto | CRÍTICO — modalidade errada | Art. 6º, XLIII, Lei 14.133/2021 |
