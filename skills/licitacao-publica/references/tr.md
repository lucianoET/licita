# Referência: TR – Termo de Referência

**Base legal:** Art. 6º, XXIII e art. 40, Lei 14.133/2021 | IN SEGES/ME nº 65/2021
**Modelo:** Câmara Nacional de Modelos de Licitações e Contratos (CGU/AGU) — "Termo de Referência –
Aquisições – Licitação e Contratação Direta", atualização DEZ/2025. É o que o TR Digital imprime;
conferido contra o TR 744030/000046/2026 assinado (`examples/samples/`).

**Gerador:** `scripts/docs_processo.py tr`. As 12 seções do corpo, na ordem do modelo (chaves JSON
em `conteudo-json.md`): 1 `objeto` · 2 `fundamentacao` · 3 `solucao` · 4 `requisitos` ·
5 `execucao` · 6 `gestao` · 7 `sancoes` · 8 `pagamento` · 9 `selecao` · 10 `valor` ·
11 `orcamento` · 12 `disposicoes`.

As seções numeradas abaixo continuam valendo como **guia de redação**, não como ordem do documento.
Duas mudam de lugar em relação ao guia: garantia/manutenção/assistência técnica (14) é subtítulo do
MODELO DE EXECUÇÃO (`execucao`), e obrigações do contratado e da contratante (9 e 10) ficam no anexo
(minuta de ata/contrato ou instrumento substitutivo do art. 95), fora do corpo do TR.

---

## O que é o TR

O Termo de Referência é o documento que **instrui o edital** e define com precisão
o que será adquirido, em que condições, e como o fornecedor será avaliado.
É o principal instrumento técnico do processo licitatório.

Para o pregão eletrônico (SRP ou não): o TR substitui o "Projeto Básico" de obras.

---

## Estrutura obrigatória (art. 40, Lei 14.133/2021)

### 1. Definição e descrição do objeto

- Descrição objetiva e sucinta do objeto licitado
- Para cada item: CATMAT/CATSER, descrição técnica, unidade de medida
- Especificações técnicas mínimas e máximas (por desempenho, não por marca)
- Admissão de marca como referência: acrescentar "ou equivalente/superior"

**Regra de ouro:** a descrição deve permitir que qualquer fornecedor habilitado
saiba exatamente o que fornecer, sem margem para interpretação.

---

### 2. Fundamentação da contratação e dos requisitos

- Referência ao ETP (número do processo / folha)
- Vinculação ao PCA (número do item)
- Justificativa técnica para cada requisito de desempenho exigido
- Para SRP: informar que a ata não gera obrigação de compra integral

---

### 3. Descrição da solução como um todo

- Descrever o objeto em contexto sistêmico (não apenas o item isolado)
- Ex: câmera IP → descrever que integra sistema CFTV existente, protocolo ONVIF exigido,
  compatibilidade com NVR em uso, etc.
- Indicar se há compatibilidade obrigatória com infraestrutura existente

---

### 4. Requisitos da contratação

#### 4.1 Requisitos técnicos
- Normas técnicas de referência (ABNT, ANATEL, IEC, etc.)
- Certificações obrigatórias (INMETRO, ANATEL, CE, FCC — conforme aplicável)
- Condições de instalação, operação e armazenamento

#### 4.2 Requisitos de sustentabilidade (quando aplicável)
- Decreto 7.746/2012 e IN SLTI 01/2010
- Eficiência energética (PROCEL, Energy Star)
- Logística reversa de eletrônicos

#### 4.3 Requisitos de habilitação
- Jurídica: CNPJ ativo, contrato social
- Fiscal/trabalhista: certidões negativas (SRFB, PGFN, FGTS, INSS, TRT)
- Econômico-financeira: capital social mínimo (≤ 10% do valor estimado — art. 69, III)
- Técnica: atestado de capacidade técnica (proporcional ao objeto; Súmula 272 TCU)
- **Atenção:** exigências desnecessárias restringem competitividade e anulam processo

---

### 5. Modelo de execução do objeto

- Condições de entrega (local, horário, prazo)
- Embalagem e acondicionamento
- Inspeção e recebimento (provisório e definitivo)
- Para serviços: frequência, local, equipe mínima, NRS/ART

---

### 6. Modelo de gestão do contrato / ata

- Designação do fiscal técnico e do gestor do contrato (art. 117)
- Procedimento de ateste da nota fiscal
- Prazo de pagamento (máximo 30 dias após ateste — art. 141)
- Penalidades por atraso na entrega
- Condições de reajuste (IPCA/INPC ou índice setorial)

---

### 7. Critérios de medição e pagamento

- Como mensurar o fornecimento (por item entregue, por serviço executado, por lote)
- Documentação exigida para emissão de NF
- Glosas e deduções por não-conformidade

---

### 8. Critérios de seleção do fornecedor

#### 8.1 Critério de julgamento
- Menor preço (padrão para bens e serviços comuns)
- Melhor técnica e preço (quando há componente subjetivo — art. 36, II)
- Maior desconto (para atas de registro de preços com tabela de referência)

#### 8.2 Critério de aceitabilidade de preços
- Preço máximo unitário aceitável (= valor estimado unitário do mapa de preços)
- Preço máximo global
- Preço anormalmente baixo: definir percentual mínimo em relação à mediana das propostas

---

### 9. Obrigações do contratado

Lista objetiva (usar numeração):

1. Entregar o objeto nas condições, prazos e especificações deste TR
2. Substituir, às suas expensas, item recusado no recebimento definitivo, no prazo de [X] dias
3. Manter, durante toda a vigência, as condições de habilitação exigidas na licitação
4. Emitir nota fiscal com as informações do empenho
5. Responsabilizar-se por danos causados a terceiros durante a execução
6. [Adicionar obrigações específicas do objeto]

---

### 10. Obrigações da contratante

Lista objetiva:

1. Efetuar o pagamento no prazo pactuado, após ateste do fiscal
2. Notificar o contratado sobre irregularidades na execução
3. Fornecer local de descarga e recebimento dos materiais
4. Emitir a Ordem de Fornecimento / Autorização de Fornecimento (AF) tempestivamente
5. [Adicionar obrigações específicas]

---

### 11. Sanções administrativas

Seguir escala proporcional (art. 156, Lei 14.133/2021):

| Infração | Sanção | Base legal |
|----------|--------|------------|
| Atraso injustificado ≤ 30 dias | Advertência ou multa de 0,5%/dia sobre o valor do item | Art. 156, II |
| Atraso injustificado > 30 dias | Multa de 1%/dia + possibilidade de rescisão | Art. 156, II + III |
| Não entrega / entrega em desacordo | Multa de 10% do valor do item + suspensão | Art. 156, II + IV |
| Comportamento inidôneo | Declaração de inidoneidade | Art. 156, VI |

---

### 12. Valor estimado

- Apresentar mapa de preços resumido (ver `planilha.md` para metodologia)
- Para SRP: informar que o valor é referencial para classificação das propostas
- Indicar dotação orçamentária ou que será reservada após registro de preços

---

### 13. Prazo de entrega / vigência

- Prazo de entrega por item (em dias corridos ou úteis, a contar da emissão da AF)
- Para SRP: prazo de validade da ata (12 meses + possibilidade de prorrogação — art. 84)
- Informar prazo de garantia / assistência técnica (se aplicável — art. 92)

---

### 14. Garantia do produto / da execução

- Garantia mínima do fabricante (indicar prazo)
- Garantia contratual de execução: quando o valor > R$ 200.000 considerar exigir
  1–5% do valor do contrato (art. 96)

---

## Redação de especificações técnicas — guia rápido

### Por desempenho (correto)
> "Câmera IP com resolução mínima de 2 megapixels (1080p Full HD), alimentação por
> PoE 802.3af, alcance de infravermelho mínimo de 30 m, índice de proteção IP67,
> conformidade com protocolo ONVIF Perfil S."

### Por marca (incorreto — viola art. 41, I)
> "Câmera Intelbras VIP 1230 B."

### Por marca com "ou equivalente" (admissível como referência)
> "Câmera IP conforme especificações acima; aceita-se como referência o modelo
> VIP 1230 B da Intelbras ou equivalente/superior."

---

## Campos mínimos por tipo de objeto

| Tipo | Campos adicionais obrigatórios |
|------|-------------------------------|
| Material permanente (eletrônico) | Garantia do fabricante ≥ 12 meses, manual em PT-BR, certificação ANATEL/INMETRO |
| Material de consumo | Prazo de validade mínimo, embalagem, ANVISA (se aplicável) |
| Serviço continuado | Frequência, equipe mínima, NRS/ART, acompanhamento mensal |
| Serviço pontual | Prazo de execução, relatório final, critério de recebimento definitivo |
| TIC (software/hardware) | LGPD (Lei 13.709/2018), segurança da informação, homologação |

---

## Checklist TR

- [ ] CATMAT/CATSER de cada item preenchido
- [ ] Especificações por desempenho (não por marca exclusiva)
- [ ] Normas ABNT/ANATEL/INMETRO citadas onde aplicável
- [ ] Habilitações justificadas e proporcionais
- [ ] Prazo de entrega definido
- [ ] Prazo de garantia definido
- [ ] Obrigações do contratado listadas
- [ ] Obrigações da contratante listadas
- [ ] Sanções com percentuais definidos
- [ ] Critério de julgamento declarado
- [ ] Preço máximo unitário e global declarado
- [ ] Referência ao ETP (processo/folha)
- [ ] SRP: prazo de validade da ata informado (12 meses)
- [ ] Fiscal técnico e gestor de contrato identificados
