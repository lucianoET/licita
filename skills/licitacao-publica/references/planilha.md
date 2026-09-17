# Referência: Planilha de Materiais e Pesquisa de Preços

**Base legal:** IN SEGES/ME nº 65/2021 | Decreto 11.462/2023 (SRP)

---

## Finalidade da planilha no processo licitatório

A planilha de materiais cumpre três funções:

1. **ETP:** subsidia a estimativa de valor para viabilidade da contratação
2. **TR:** define o preço máximo aceitável por item e o valor global estimado
3. **SRP:** compõe a "Ata de Preços de Referência" que orienta a classificação das propostas

---

## Estrutura de colunas obrigatória

| Coluna | Campo | Observação |
|--------|-------|------------|
| A | Nº do item | Sequencial único |
| B | CATMAT/CATSER | Código do catálogo COMPRASNET; usar "–" se inexistente |
| C | Descrição do objeto | Texto técnico conforme TR; evitar abreviações |
| D | Unidade de medida | UN, CX, M, KG, KIT, ROLO, PAR, etc. |
| E | Quantidade estimada | Inteiro; para SRP = quantidade máxima do período |
| F | Valor unitário estimado (R$) | Mediana das pesquisas válidas |
| G | Valor total estimado (R$) | = E × F (fórmula Excel) |
| H | CATEGORIA / GRUPO | Para agrupamento em lotes ou abas |
| I | Nível de qualidade | BÁSICO / INTERMEDIÁRIO / PREMIUM (para SRP com variações) |
| J | Fontes de pesquisa | Referência das 3+ cotações usadas (resumo) |
| K | Data da pesquisa | Para controle de validade (IN 65 não estabelece prazo, mas < 6 meses é seguro) |
| L | Observações | Notas técnicas, alertas, CATMAT provisório |

---

## Metodologia de pesquisa de preços (IN SEGES/ME 65/2021)

### Fontes válidas — usar na seguinte ordem de preferência

1. **Painel de Preços** (paineis.compras.gov.br) — fonte primária oficial
2. **Banco de Preços em Saúde** (BPS) — para itens de saúde
3. **Contratações públicas anteriores** (PNCP, compras.gov.br) — compras < 12 meses
4. **Pesquisa direta com fornecedores** (mínimo 3 fornecedores distintos por item)
5. **Pesquisa em sítios eletrônicos especializados** (e-commerce B2B confiável)
6. **Tabelas referenciais** (SINAPI, SICRO para obras/serviços de engenharia)
7. **Pesquisa com outros órgãos públicos** (SIC, ligação telefônica documentada)

### Regras de validade

- Mínimo **3 fontes distintas e válidas** por item
- Eliminar valores com desvio padrão superior a 50% da média (outilers)
- Usar a **mediana** como valor estimado (não a média — mais robusto a outliers)
- Documentar: fornecedor/fonte, CNPJ (se empresa), data da cotação, nº do orçamento/tela

### Quando usar apenas 1 ou 2 fontes

Admissível quando:
- Objeto for produzido por fabricante exclusivo (justificar)
- Pesquisa exaustiva não logrou 3 respostas em 10 dias úteis (documentar tentativas)
- Fonte única for o Painel de Preços com amostra ≥ 3 compras governamentais

---

## Estrutura por categoria / aba recomendada para SRP

Organizar a planilha em abas por sistema/categoria para facilitar análise:

| Aba | Conteúdo |
|-----|---------|
| ÍNDICE | Resumo de categorias, total de itens, valor estimado por grupo |
| CFTV_CAMERAS | Câmeras IP por modelo e nível |
| GRAVACAO_VMS | NVRs, HDs, cartões SD, VMS |
| REDES_ATIVOS | Switches, roteadores, APs, conversores |
| CONTROLE_ACESSO | Controladoras, leitores, fechaduras, motores |
| DETECCAO_ALARME | PIR, barreiras IR, detectores, centrais |
| MONIT_AMBIENTAL | Sensores IoT, gateways, câmera termográfica |
| ALIMENTACAO | Fontes, nobreaks, baterias, DPS |
| CABEAMENTO | Cabos, conectores, eletrodutos, racks |
| SOM_COMUNICACAO | Amplificadores, cornetas, telefones IP |
| FERRAMENTAS | Equipamentos de manutenção e diagnóstico |
| CONSUMIVEIS | Materiais de consumo e componentes |
| RESUMO_GERAL | Consolidação com subtotais por categoria |

---

## Regras específicas para SRP (Sistema de Registro de Preços)

### O que o SRP permite
- Registrar preços para aquisição futura sem comprometimento imediato de dotação
- Qualquer órgão participante pode aderir à ata (carona — art. 86, Lei 14.133)
- Quantidade máxima não precisa ser adquirida integralmente

### O que o SRP exige na planilha
- Quantidade **máxima estimada** para o período de 12 meses (base para o edital)
- Quantidade **mínima garantida** apenas se o TR a prever (facultativo)
- Separação clara de itens com variação de qualidade (evitar especificação genérica)
- Indicação de lote único, lote por categoria ou item isolado

### Vantagens de separar itens por nível (BÁSICO/INTERMEDIÁRIO/PREMIUM)
- Permite ao órgão escolher o nível de qualidade conforme orçamento disponível no momento
- Cria competição horizontal (fornecedor premium compete com básico se preço compensar)
- Facilita justificativa de escolha no processo de compra da ata

---

## Como descrever o item na planilha

### Descrição curta (para o campo "Descrição do Objeto")
Seguir o padrão: **TIPO + CARACTERÍSTICA PRINCIPAL + ESPECIFICAÇÃO MÍNIMA + REFERÊNCIA**

Exemplo:
> CÂMERA IP BULLET EXTERNA, 2MP, PoE 802.3af, IR 30 m, IP67, ONVIF.
> Ref.: VIP 1230 B Intelbras ou equivalente/superior.

### Descrição longa (para o campo "Especificação" no TR)
Expandir com todos os parâmetros técnicos relevantes, normas e certificações.

---

## CATMAT — orientação de preenchimento

- Consultar em: https://www.comprasgovernamentais.gov.br/paginas/catmat
- Buscar por palavra-chave do item
- Se não encontrar código específico, usar o código da classe mais próxima
- Registrar na coluna K: "CATMAT provisório — confirmar com DLCA/setor de compras"
- Nunca deixar o campo em branco no TR; usar "–" com justificativa se inexistente

### Códigos frequentes neste tipo de SRP

| Código | Descrição |
|--------|-----------|
| 322027 | EQUIPAMENTO DE COMUNICAÇÕES / ELETRÔNICO |
| 320268 | EQUIPAMENTO DE REDE E TRANSMISSÃO DE DADOS |
| 467548 | CABO DE REDE CAT 5E |
| 467549 | CABO DE REDE CAT 6 |
| 481103 | NOBREAK / FONTE ININTERRUPTA |
| 297526 | BATERIA RECARREGÁVEL |
| 355368 | FERRAMENTAS MANUAIS |
| 601320 | ABRAÇADEIRA PLÁSTICA |
| 348273 | ÁLCOOL ISOPROPÍLICO |
| 404467 | SOLDA ESTANHO |

---

## Checklist da planilha

- [ ] Todas as colunas obrigatórias preenchidas (A–H)
- [ ] CATMAT de cada item verificado no catálogo oficial
- [ ] Mínimo 3 fontes de pesquisa por item relevante (>R$ 500 unit.)
- [ ] Mediana calculada corretamente (não média)
- [ ] Valores com "A COTAR" identificados e marcados para pesquisa posterior
- [ ] Fórmulas de subtotal e total sem erros (=E×F)
- [ ] Aba RESUMO_GERAL consolidando valores por categoria
- [ ] Data da pesquisa registrada em cada item
- [ ] Nível de qualidade (BÁSICO/INTERMEDIÁRIO/PREMIUM) definido por item
- [ ] Itens de SRP marcados com alerta: "SRP não obriga compra integral"

---

## API SERPRO — Pesquisa de Preços no Compras.gov.br

### Autenticação
Token Bearer JWT, válido 10 minutos.
Capturar no DevTools (F12 > Network > XHR) enquanto logado no Compras.gov.br.
Verificar validade imediatamente: decodificar payload JWT e checar campo exp.

### Fluxo por item (sempre quantidade=1 na pesquisa, independente do processo)
1. POST /v1/itens-cotacao/cotacao/{idCotacao} → cria item
2. PUT /v1/itens-cotacao/{id}/{catmat}/M → associa CATMAT
3. POST /v1/itens-cotacao-fonte-compra/item-cotacao/{id} → busca compras
   body: {esfera:["F"], quantidadeTempo:12, unidadeTempo:"M", formas:["SISRP","SISPP"]}
4. GET /v1/itens-cotacao-fonte/item-cotacao/{id}?sort=precoUnitario,asc → lista preços
5. PUT /v1/itens-cotacao-fonte/{idFonte}  body: true/false → habilitar/desabilitar
6. GET /v1/itens-cotacao/{id}/consolidacoes → mediana final

### Critério de seleção de fontes
- Selecionar 2-3 preços próximos ao valor de mercado (V.REF.MERCADO da planilha)
- Preferencialmente iguais ou ligeiramente acima (mediana > mercado = mais seguro)
- Desabilitar: preços abaixo de 50% do mercado OU acima de 3× o mercado
- NUNCA deletar fontes: usar apenas PUT false para desabilitar
- Com apenas 1 fonte: verificar se é representativa; se não, ampliar busca

### Itens sem resultado no PNCP
1. Tentar CATMAT alternativo (classe similar)
2. Ampliar esfera: adicionar "E" (estadual) e "M" (municipal)
3. Usar item similar por função e faixa de preço (IN SEGES 65/2021)
4. Se ainda sem resultado: registrar [SEM DADOS PNCP] e usar teto +30% como V.UNIT.TR

---

## Embalagens comerciais comuns e CATMAT

| Item | Embalagem padrão | UN processo | CATMAT típico |
|------|-----------------|-------------|--------------|
| Parafuso M6 inox | CX/100 | CX | 150413 |
| Fita isolante PVC | ROLO 10m | ROLO | 410467 |
| Fita autofusão | ROLO 5m | ROLO | 410467 |
| Abraçadeira nylon | PCT/100 | PCT | 601320 |
| Solda estanho | CARRETEL 500g | UN | 404467 |
| Álcool isopropílico | GALÃO 5L | UN | 348273 |
| Cabo UTP Cat6 | BOBINA 305m | UN | 467549 |
| Fibra drop 1FO | BOBINA 1000m | BOBINA | 348309 |
| Câmera IP | UN | UN | 322027 |
| Switch gerenciável | UN | UN | 320268 |
| Nobreak | UN | UN | 481103 |
| Bateria VRLA | UN | UN | 297526 |


---

## Aba FONTES — trilha de auditoria (IN SEGES/ME 65/2021)

Gerada automaticamente por `srp_main.py --abertos` (e por `pa.auditar()` em qualquer script).
Uma linha por fonte consultada, agrupada por item:

| Campo | Origem |
|---|---|
| ITEM, CATMAT, DESCRIÇÃO DO ITEM | item do processo |
| PREÇO, HABILITADA, MOTIVO | decisão da composição da mediana |
| FORNECEDOR, CNPJ, MARCA | fonte |
| UASG, ÓRGÃO, UF, DATA DA COMPRA, FORMA, MODALIDADE | compra de origem |
| ID COMPRA (texto), ITEM DA COMPRA, ORIGEM | rastreio até o registro público |

Motivos: `habilitada: compõe a mediana` · `desabilitada: fora da faixa de 0,33 a 3,00 vezes o
preço-alvo` · `desabilitada: não selecionada na composição da mediana` · sem alvo, a faixa é
3x a mediana dos preços.

O JSON `<planilha>_auditoria.json` traz os mesmos dados mais `endpoint` e `parametros` da consulta —
é o que sustenta o processo numa auditoria.
