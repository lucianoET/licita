# PESQUISA DE PREÇOS NO PNCP — METODOLOGIA CORRETA POR ITEM

**Base legal:** IN SEGES/ME nº 65/2021 | Manual Compras.gov.br (pesquisa de preços)

---

## REGRA FUNDAMENTAL: a pesquisa dá REFERÊNCIA DE PREÇO, não especificação

O objetivo da pesquisa é obter uma **referência de preço** para o item do processo.
Quem define o que será comprado é a **especificação do TR** — o CATMAT escolhido na
pesquisa **não** é a descrição do item e nunca deve ser copiado para o TR.

Cada item da cotação recebe busca de fontes própria, seleção própria (habilitar/desabilitar)
e mediana própria, composta ao seu preço-alvo.

**Quantidade da pesquisa é sempre 1**, na unidade do item **após a otimização de embalagem**.
Preço de fonte em outra unidade (UN contra CX/PCT) não é comparável: a aba FONTES registra a
unidade de cada fonte e alerta quando uma habilitada diverge da unidade do item.

**Preço-alvo = preço de mercado (link/cotação da internet) x overprice.** Ele vem de fora da
pesquisa; a pesquisa só procura preços públicos que sustentem esse valor.

**CATMAT é chave de busca, e pode ser SIMILAR — não precisa ser exato.** Procura-se pelo termo
simples ("parafuso"), escolhe-se uma descrição/CATMAT com contratações suficientes e usa-se
quantidade 1 com a unidade do item (UN, M, CX com 5...).

**Um item de pesquisa pode servir a vários itens do TR** quando são variantes de preço próximo
(caixa de parafuso M2, M3, M4). O limite prático adotado: preços-alvo dentro de **30%** entre si —
aí o compartilhamento é registrado como justificativa na trilha de auditoria.

**O critério de aceitação da CATMAT é a MEDIANA, não a descrição.** Como a CATMAT é só chave de
busca, é legítimo usar um item de descrição diferente (ex.: parafuso de trator comprado como
"cabeça cilíndrica") desde que dê para compor a mediana perto do preço-alvo. A CATMAT só é
imprópria quando não sustenta a referência:

- nenhuma fonte de preço no período; ou
- mediana composta a mais de 20% do preço-alvo (PASSO 5).

Nesses dois casos `srp_main --abertos` registra ALERTA na aba FONTES com a descrição oficial da
CATMAT (contexto) e sugere as CATMATs com mais contratações para o termo. **A troca é decisão do
oficial** — o script não altera a CATMAT sozinho.

**Erro a evitar:** a mesma CATMAT servindo a itens de preços-alvo muito diferentes (fonte de
alimentação de R$ 45 e câmera IP de R$ 585): a mediana única não representa nenhum dos dois.

---

## REGRA FUNDAMENTAL 2: descrição da BUSCA ≠ descrição do TR

A descrição usada na pesquisa de preço é **mais simples** que a do Termo de Referência.
O objetivo é achar item **parecido com muitas contratações** para compor a mediana perto do
preço-alvo — não casar a especificação exata.

- TR: `cabo de rede cat6, 24 AWG, cobre trançado, CMX...` → Pesquisa: `cabo de rede`.
- Escolher a classificação/CATMAT que tenha **mais preços** (mais contratações = mediana mais
  estável e fácil de compor).
- O **CATMAT é determinado na própria pesquisa** (pela busca simples), mais fácil que pela spec.
- Item **pode não ter CATMAT** — busca por descrição mesmo; não forçar código.
- O **preço-alvo vem do mercado** (link/cotação do produto), não da pesquisa. A mediana é
  **composta** ao alvo (ver seção de seleção de fontes); itens similares com alvos próximos
  podem compartilhar a mesma mediana.

No código: `desc_busca` (simples, alimenta a pesquisa / `kwPncp`) é separada de `desc_tecnica`
(detalhada, vai pro TR). `precos_abertos.compor_mediana` faz a composição ao alvo.

---

## CATMAT ESPECÍFICO POR TIPO — Carpintaria / Ferramentas / Pintura

### FERRAMENTAS MANUAIS
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Alicate (qualquer tipo) | 278666 / 468613 / 468615 / 445372 | usar o código específico do alicate |
| Chave de fenda / phillips | 445941 | |
| Chave combinada / fixa | 330640 / 601810 | |
| Chave inglesa (ajustável) | 602157 / 602158 | |
| Chave grifo | 424025 | |
| Arco de serra | 215155 | |
| Lima (chata/redonda/triangular) | 338129 | |
| Marreta | 377501 | |
| Rebitador | 486503 / 441194 | |
| Trena | 467077 / 601641 | |
| Trincha / pincel | 466026 / 466338 / 467558 / 467559 / 485779 | usar código do tamanho específico |
| Espátula | 320819 | |
| Desempenadeira | 436485 | |

### CARPINTARIA — FIXAÇÃO E CONSUMÍVEIS
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Parafuso autoatarraxante | 150413 | mesmo para todas variações de bitola |
| Parafuso sextavado + porca | 150413 | |
| Parafuso fibrocimento | 368937 | |
| Prego galvanizado | 333252 | |
| Cola PVA | 303971 | |
| Adesivo silicone | 280791 | |
| Selante PU | 313052 | |
| Espuma expansiva | 389890 | |
| Disco de corte | 377362 | |
| Arame galvanizado | 242301 | |
| Cadeado | 244932 | |

### CARPINTARIA — LIXAS
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Lixa madeira/massa (qualquer grão) | 293863 / 326561 | buscar pelo grão específico |
| Lixa ferro (qualquer grão) | 385142 / 407789 | buscar pelo grão específico |

### CARPINTARIA — MADEIRAS E PAINÉIS
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Compensado (qualquer esp.) | 370600 | buscar "chapa compensado Xmm" |
| MDF (qualquer esp.) | 370600 | buscar "MDF Xmm" — pool maior |
| Madeira pinus (tábua/caibro) | 370585 | buscar "madeira pinus tábua" |
| Madeira cedro rosa | 370585 | DOF obrigatório — poucos resultados PNCP |
| Madeira balsa | 370585 | baixíssima frequência — usar mercado |
| Acrílico extrusado | 370699 | buscar "chapa acrílico Xmm" |

### PINTURA INDUSTRIAL — SOLVENTES
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Aguarrás mineral | 429924 | buscar por volume (0,9L / 5L) |
| Thinner (qualquer tipo) | 259734 / 259735 | 259734=uso geral; 259735=laca/esmalte |
| Diluente estireno | 407439 | |
| Catalisador MEKP | 464805 | |

### PINTURA INDUSTRIAL — TINTAS E VERNIZES
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Esmalte sintético (qualquer cor) | 289790 | buscar "esmalte sintético + cor" |
| Tinta epóxi | 289790 | buscar "tinta epóxi marinha" |
| Tinta alquídica | 289790 | |
| Primer / fundo anticorrosivo | 248983 | |
| Verniz (qualquer tipo) | 289790 | buscar "verniz acetinado" ou "verniz marítimo" |
| Spray automotivo | 289790 | buscar "tinta spray automotivo" |
| Tinta automotiva | 289790 | |
| Massa poliéster | 240495 | |
| Massa corrida PVA | 240495 | |

### PINTURA INDUSTRIAL — FIBRA E COMPOSTOS
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Manta fibra de vidro | 458189 | |
| Tecido fibra de vidro | 458189 | |
| Resina poliéster | 380513 | |
| Gel coat | 380513 | |
| Cola laminação | 605218 | |

### PINTURA INDUSTRIAL — ACESSÓRIOS
| Produto | CATMAT | Obs |
|---------|--------|-----|
| Lixa d'água (qualquer grão) | 263678 | buscar grão específico |
| Lixa seco (qualquer grão) | 385147 | buscar grão específico |
| Disco flap | 475834 | |
| Fita crepe | 278972 | |
| Papel kraft | 391483 | |
| Rolo de espuma | 396242 | |
| Rolo la bernina/lã | 404276 / 453726 | |
| Filtro respirador | 377790 | |
| Respirador face inteira | 425526 | |
| Estopa (crua/branqueada) | 395290 | |
| Pano descartável | 395290 | |
| Coador de tinta | 605161 | |
| Copo para catálise | 452371 | |

---

## ALGORITMO DE PESQUISA POR ITEM

Para cada item da cotação, executar na ordem:

### PASSO 1 — Inserir item com CATMAT correto
```
POST /v1/itens-cotacao/cotacao/{COT}
body: [{"descricao":"...", "siglaUnidadeFornecimento":"UN", "tipo":"M", "quantidade":1}]

GET item criado → idItemCotacao
GET item → PUT com body incluindo codigoCatmat específico
```

### PASSO 2 — Buscar fontes (esfera federal, 12 meses)
```
POST /v1/itens-cotacao-fonte-compra/item-cotacao/{id}
body: {"esfera":["F"], "quantidadeTempo":12, "unidadeTempo":"M", "formas":["SISRP","SISPP"]}
```
Se retornar 0 fontes:
→ Tentar esfera ["F","E","M"] (adicionar estadual e municipal)
→ Tentar quantidadeTempo: 24 (ampliar para 24 meses)
→ Tentar CATMAT alternativo (classe mais ampla)

### PASSO 3 — Listar fontes e classificar por proximidade ao preço-alvo
```
GET /v1/itens-cotacao-fonte/item-cotacao/{id}?page=0&size=50&sort=precoUnitario,asc
```

Para cada fonte, calcular:
```python
preco_alvo = v_mercado * 1.30  # teto do TR
razao = fonte.precoUnitario / preco_alvo

# Classificação:
# ÓTIMA:   0.70 ≤ razao ≤ 1.10  (dentro da faixa ideal)
# BOA:     0.50 ≤ razao < 0.70 ou 1.10 < razao ≤ 1.50
# OUTLIER: razao < 0.30 ou razao > 3.0 (desabilitar)
```

### PASSO 4 — Seleção de fontes (REGRAS OBRIGATÓRIAS)

**Mínimo 2 fontes, máximo 5 fontes habilitadas.**

**Regra 1 — Pelo menos 1 SISRP ou SISPP:**
Uma das fontes habilitadas deve ser de compra governamental
(campo `tipoFonte` == "SISRP" ou "SISPP", ou compra com `srp: true`).

**Regra 2 — Desabilitar outliers:**
Sempre desabilitar fontes com razao < 0.30 ou razao > 3.0.
Usar `PUT /v1/itens-cotacao-fonte/{fid}` com body `false`.

**Regra 3 — Preferência por similaridade de descrição:**
Comparar `descricao` da fonte com a descrição do item.
Palavras-chave do produto devem aparecer na fonte habilitada.

**Regra 4 — Mediana = preço de referência:**
Habilitar 2-3 fontes que produzam mediana mais próxima do preco_alvo — **para cima ou para
baixo, sem preferência de lado** (empate: preferir 3 fontes, depois a combinação mais coesa).
Com 2 fontes: mediana = média das duas → selecionar par mais próximo do alvo.
Com 3 fontes: mediana = valor do meio → selecionar triplo onde valor central ≈ alvo.

**Regra 5 — Nunca remover fonte:** ao encerrar a edição do item, TODOS os preços permanecem
no item, habilitados e desabilitados (`PUT .../itens-cotacao-fonte/{id}` com `true`/`false`).
A lista completa é a prova documental da pesquisa (IN 65/2021) e é o que a aba FONTES exporta.

### PASSO 5 — Verificar mediana resultante
```
GET /v1/itens-cotacao/{id}
→ campo mediana
```

Comparar com preco_alvo — o que vale é a PROXIMIDADE, não o lado:
- diferença até 20% (para mais ou para menos) → OK, a mediana vira o preço de referência do TR
- diferença acima de 20% → rever a seleção de fontes; persistindo, rever o preço-alvo
  (o mercado mudou) ou trocar a CATMAT de busca por uma com mais contratações

### PASSO 6 — Registro na planilha
Para cada item: MED.PNCP | N.FONTES | CV% | STATUS (OK / REVISAR / SEM DADOS)

---

## ITENS SEM RESULTADO — PROTOCOLO

1. **Ampliar esfera** → adicionar E e M
2. **Ampliar período** → 24 meses
3. **CATMAT alternativo** → tentar classe mais ampla (ex: 370600 → 370000)
4. **Item similar** (IN SEGES 65/2021 Art. 5, §2°):
   - Mesmo CATMAT, mesmo faixa de preço, mesmo mercado fornecedor
   - Ex: lixa P120 pode referenciar lixa P80 se pool maior
   - Documentar: "Preço obtido por similaridade com item CATMAT 293863 (lixa madeira grão 80)"
5. **Última opção** → usar mercado (3 orçamentos e-commerce) com nota [SEM DADOS PNCP]

---

## ITENS COM ALTA DISPERSÃO (CV > 100%)

CV alto = descrição genérica captou itens de categorias diferentes.
Solução: refinar descrição do item antes de buscar fontes.
Exemplos:
- "TINTA ESMALTE" → "TINTA ESMALTE SINTETICO BRANCO BRILHANTE 3,6L" (mais específico)
- "PARAFUSO" → "PARAFUSO AUTOATARRAXANTE M5X30MM CX 100UN"
- "LIXA" → "LIXA AGUA P400 PCT 10 FOLHAS"

---

## SIMILARIDADE ENTRE ITENS (IN SEGES 65/2021)

Um mesmo item de pesquisa pode ser reaproveitado para vários itens do mapa/TR.
Critério automatizado (`--simplificar` e alerta da aba FONTES): preços-alvo dentro de 30%.

Itens podem compartilhar fontes se:
1. Mesmo CATMAT de classe
2. Descrição com palavras-chave em comum ≥ 50%
3. Faixa de preço similar (razao entre eles < 2.0)
4. Mesmo mercado fornecedor (mesma categoria comercial)

Exemplos válidos:
- Lixa P120 madeira ↔ Lixa P80 madeira (mesmo CATMAT 293863)
- Parafuso M4×16mm ↔ Parafuso M4×25mm (mesmo CATMAT 150413, mesma classe)
- Trincha 2" ↔ Trincha 3" (mesma família, preço próximo)

Exemplos NÃO válidos:
- Verniz acetinado ↔ Tinta esmalte (mercado diferente)
- Lixa madeira ↔ Lixa ferro (aplicação diferente, preço diferente)
- MDF 3mm ↔ MDF 25mm (preço muito diferente)

---

## RESUMO DO FLUXO AUTOMATIZADO (por token)

Token dura ~10 min. Processar lotes de ~30 itens por token.
Priorizar: itens com maior valor estimado primeiro (maior impacto no total).

Sequência por lote:
1. Inserir itens com CATMAT correto (lote de 30, paralelo)
2. Buscar fontes (todos do lote, paralelo)
3. Selecionar fontes por item (sequencial — precisa de lógica por item)
4. Coletar medianas (paralelo)

Salvar estado após cada etapa (JSON) para retomar com novo token.


---

## FLUXO MANUAL NO COMPRAS.GOV (o que o código automatiza)

1. Adicionar item na pesquisa.
2. Buscar pelo termo simples do produto (ex.: `parafuso`) — não pela especificação do TR.
3. Escolher uma descrição/CATMAT **similar** entre as primeiras; preencher quantidade **1**
   — a cotação é unitária — na **unidade do item depois da otimização de embalagem**:
   item otimizado para PCT com 100 cota 1 PCT com 100, não 1 UN. Unidades possíveis: UN, M,
   CX com 5, PCT com 100...
4. Abrir o item em **editar**: se houver preços suficientes, ordenar por preço e ir
   habilitando/desabilitando até a mediana chegar perto do preço-alvo.
5. Encerrar a edição **mantendo todos os preços no item** (habilitados e desabilitados).
6. Repetir para cada item — reaproveitando o mesmo item de pesquisa nas variantes de preço próximo.

No código: passos 2-3 = `desc_busca`/CATMAT; passo 4 = `pa.compor_mediana`;
passo 5 = `PUT` com `true`/`false` (`srp_por_item.planejar_fontes`); passo 6 = `--simplificar`.


---

## DESCOBRIDOR DE CATMAT (automatiza os passos 2 e 3 do fluxo manual)

```bash
python3 scripts/precos_abertos.py --sugerir "fita isolante"
python3 scripts/precos_abertos.py --conferir 410467 "fita isolante"
```

Como funciona: termo simples → **PDM** (padrão descritivo; o nome do PDM é o substantivo do
produto) → itens do PDM → ranqueados pelo **número de contratações** no período, lidas do
painel de preços. Mais compras = mediana mais estável e mais fácil de compor ao alvo.

- O nome da **classe** não serve de índice: "câmera" vive na classe "EQUIPAMENTO DE GRAVAÇÃO E
  REPRODUÇÃO DE VÍDEO". Por isso a busca é por PDM.
- O catálogo de PDMs (~15 mil) é baixado uma vez e fica em cache por 30 dias
  (`~/.cache/dev_licita/catalogo_pdm.json`, ou `CATALOGO_PDM_CACHE`).
- `--conferir` compara o **substantivo** do catálogo (trecho antes da primeira vírgula) com o
  item pedido: "fita" no meio da especificação de uma SACOLA não vale correspondência.
- No `srp_main --abertos`, a conferência e as sugestões são disparadas quando a CATMAT **não
  sustenta o alvo** (sem fontes, ou mediana a mais de 20% do alvo) — não por diferença de
  descrição. **O script não troca a CATMAT sozinho.**
