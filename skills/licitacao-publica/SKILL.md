---
name: licitacao-publica
description: >
  Especialista em documentação de processos licitatórios públicos brasileiros (Lei 14.133/2021).
  Acionar SEMPRE que o usuário mencionar: pedido de material, DFD, ETP, Termo de Referência (TR),
  planilha de materiais/orçamento, pesquisa de preços, SRP, CATMAT, CATSER, edital, contrato
  administrativo, compras.gov, PNCP, pregão eletrônico, dispensa, inexigibilidade, ou enviar
  uma lista de links/descrições/modelos de produtos para processar. Cobre o ciclo completo:
  pedido de material → DFD → ETP → TR → Planilha → Pesquisa PNCP → Edital → Contrato.
---

# Skill: Processo Licitatório Público — Ciclo Completo

Lei 14.133/2021 | IN SEGES 65/2021 | API SERPRO (Compras.gov.br)

---

## Contexto institucional (capturar uma vez por sessão)

Órgão/UASG | Modalidade | Natureza do objeto | Responsável | Destino do texto

Dados CMASM já conhecidos (usar como padrão):
- OM: Centro de Mísseis e Armas Submarinas Almirante Luiz Antonio Pinto de Neves
- Sigla: CMASM | UASG: 744030
- Endereço entrega: Ilha do Engenho, s/n° – Porto Velho – CEP 24.426-147 – São Gonçalo/RJ, seg–sex 9h–15h
- Foro: Justiça Federal/RJ – Seção Judiciária do RJ
- Tabela de itens sempre como Anexo I separado do corpo do TR

---

## Seleção rápida por solicitação

| O usuário enviou / pediu | Ação imediata |
|---|---|
| Lista de links / itens / pedido | Etapas 0→1→2→3 — ler references/pedido.md |
| Token Bearer + planilha pronta | Etapa 4 — ler references/planilha.md (seção API SERPRO) |
| "Montar o mapa de preços" / aprovar preços | MCP — ler references/mcp.md |
| "Gerar ETP" | Etapa 5 — ler references/etp.md |
| "Gerar TR" | Etapa 5 — ler references/tr.md |
| CSV do PNCP | Preencher colunas MED.PNCP e N.FONTES na planilha |
| Revisão de documento | Executar references/checklist.md |

---

## ETAPA 0 — Receber o pedido de material

Ler references/pedido.md ANTES de processar qualquer pedido.

Formatos aceitos:
- Link de produto (ML, KaBuM, Amazon, TudoForte, fabricante)
- Descrição completa (título do produto)
- Modelo/referência (ex: VIP 1430 D)
- Texto livre (ex: fita isolante, parafuso m6 inox)
- Planilha Google Sheets ou Excel

Regras:
- QTD SOL = 1 quando não especificada
- Itens duplicados → consolidar com nota de rastreabilidade
- Busca genérica (Google search) → tratar como texto livre, usar preço médio

---

## ETAPA 1 — Otimização de embalagem

Três colunas de quantidade:
- QTD SOL: quantidade solicitada pelo setor
- QTD OTM: quantidade na embalagem comercial otimizada
- QTD: quantidade adotada no processo licitatório

Embalagens padrão:
- Parafusos/porcas/arruelas: CX/50 ou CX/100
- Cabos UTP: BOBINA 305 m
- Fibra óptica drop: BOBINA 1000 m ou 2000 m
- Fita isolante/autofusão: ROLO (10 ou 20 m)
- Abraçadeiras: PCT/100
- Solda estanho: CARRETEL 500 g ou 1 kg
- Álcool isopropílico: GALÃO 5 L ou FRASCO 1 L
- Equipamentos eletrônicos: UN (sem agrupamento)
- Pilhas/fusíveis: CX ou PCT

Documentar sempre: coluna EMBALAGEM/CONVERSÃO explica o raciocínio da otimização.

---

## ETAPA 2 — CATMAT e preço de mercado

- Sugerir CATMAT pelo tipo de item
- Registrar preço de referência (link ou busca web)
- Calcular automaticamente TETO+30% e TETO+50%
- Item similar: aceito quando comparável em preço, mercado e disponibilidade (IN SEGES 65/2021)
- Sem preço: marcar [A PESQUISAR]

---

## ETAPA 3 — Planilha do processo (.xlsx)

Aba PEDIDO: Nº | QTD SOL | ENTRADA | PRODUTO IDENTIFICADO | V.REF.MERCADO | OBS

Aba PROCESSO:
Nº | CATMAT | QTD SOL | QTD OTM | QTD | UN | EMBALAGEM/CONVERSÃO |
DESCRIÇÃO DO OBJETO | V.MERCADO | TETO+30% | TETO+50% | MED.PNCP | Δ% | V.UNIT.TR | OBS

Fórmulas:
- Δ% = IF(MED.PNCP>0, (MED.PNCP/V.MERCADO)-1, "")
- V.UNIT.TR = IF(MED.PNCP>0, MED.PNCP, TETO+30%)
- Total = SUMPRODUCT(QTD × V.UNIT.TR)

Descrição técnica: por desempenho, não por marca exclusiva.
Sempre acrescentar "Ref.: [Marca Modelo] ou equivalente/superior."

---

## MCP — Mapa Comparativo de Preços (ponto de partida)

Ler references/mcp.md. Um `.xlsx` por processo (abas ITENS, PROCESSO, FONTES) com os itens, o preço
de internet com link, o overprice e o preço-alvo. É dele que saem a pesquisa de preços e os
documentos; a aba PROCESSO guarda NUP, objeto e o estado (RASCUNHO → APROVADO → PESQUISADO).

```bash
P=scripts/mcp_processo.py
python $P --arquivo MCP_ELETRICA_2026.xlsx --novo pedido.txt   # cria do pedido
python $P --arquivo MCP_ELETRICA_2026.xlsx                     # estado + pendências
python $P --arquivo MCP_ELETRICA_2026.xlsx --pesquisa          # alvo pelo PNCP (itens sem preço de loja)
python $P --arquivo MCP_ELETRICA_2026.xlsx --aprovar           # valida e carimba
```

Cascata do preço: preço de loja (com link) → mediana do PNCP como alvo, **sem overprice** →
`PENDENTE`. Item `PENDENTE`, sem alvo, sem descrição para o TR, com marca sem "ou equivalente" ou
com quantidade inválida bloqueia a aprovação.

**A pesquisa de preços (ETAPA 4) só roda com o MCP aprovado.** A aprovação carimba data/hora e a
assinatura das colunas que mudam o resultado; se a assinatura não bater, o MCP mudou depois de
aprovado e a etapa para pedindo nova aprovação. A pesquisa escreve apenas CATMAT, MEDIANA e a aba
FONTES — a DESCRIÇÃO (TR) é do usuário.

---

## ETAPA 4 — Pesquisa de preços

Dois caminhos:

**4a. Sem token (preferencial p/ referência) — Compras Dados Abertos.**
Preço homologado por CATMAT, API pública, sem Bearer:
```bash
python3 scripts/precos_abertos.py --catmat 467549 150413 --alvo 585 14 --estado RJ
python3 scripts/precos_abertos.py --catmat 150413 150413 --alvo 14 18 --simplificar 15
```
**Composição da mediana** (coluna "Compor"): com `--alvo`, seleciona 2-3 preços cuja mediana
fique próxima e, de preferência, >= ao alvo (teto do TR) — em vez da mediana bruta de todos.
`--simplificar PCT` faz itens com alvos próximos compartilharem a mesma mediana (a maior do
grupo) — ex.: parafuso M6/M8. Sem `--alvo`, só devolve a mediana bruta. Ver `docs/apis_governo.md`.

**4b. Com token Bearer (API SERPRO) — para montar a cotação oficial no Compras.gov.br.**

Requer token Bearer (10 min). Copiar do DevTools do Compras.gov.br.
Verificar validade imediatamente ao receber. Processar lote de ~30 itens por token.

Endpoints confirmados funcionais:
BASE = https://pesqpreco.estaleiro.serpro.gov.br/pesquisa-precos-backend

POST /v1/itens-cotacao/cotacao/{idCotacao}
  body: [{codigo, descricao, siglaUnidadeFornecimento, tipo:"M", quantidade:1}]
  SEMPRE quantidade=1 — independente do que está na planilha do processo.

PUT /v1/itens-cotacao/{idItemCotacao}/{catmat}/M
  Associa CATMAT ao item.

POST /v1/itens-cotacao-fonte-compra/item-cotacao/{idItemCotacao}
  body: {esfera:["F"], quantidadeTempo:12, unidadeTempo:"M", formas:["SISRP","SISPP"]}
  Busca compras federais dos últimos 12 meses. Máximo: 12 meses/365 dias.

GET /v1/itens-cotacao-fonte/item-cotacao/{idItemCotacao}?page=0&size=20&sort=precoUnitario,asc
  Lista fontes ordenadas por preço crescente.

PUT /v1/itens-cotacao-fonte/{idItemCotacaoFonte}  body: true ou false
  Habilita (true) ou desabilita (false) uma fonte.
  REGRA CRÍTICA: NUNCA deletar fontes — apenas desabilitar com PUT false.

GET /v1/itens-cotacao/{idItemCotacao}/consolidacoes
  Retorna mediana, média, min, max das fontes habilitadas.

GET /v1/cotacoes/{idCotacao}/relatorio/csv
  Exporta CSV completo da pesquisa.

Critério de seleção de fontes:
- Selecionar 2-3 preços próximos ao V.MERCADO da planilha
- Preferir preços ligeiramente acima do mercado (mediana > mercado = mais seguro)
- Desabilitar outliers: acima de 3× o mercado ou abaixo de 50% do mercado
- Registrar: CATMAT PNCP, mediana, data, nº fontes habilitadas

**Descobridor de CATMAT** (a CATMAT é chave de busca, não especificação):
```bash
python3 scripts/precos_abertos.py --sugerir "fita isolante"      # ranqueia por nº de compras
python3 scripts/precos_abertos.py --conferir 410467 "fita isolante"
```
Descrição diferente do item NÃO é problema: a CATMAT é chave de busca e vale a que permitir
compor a mediana perto do alvo. O alerta só aparece quando a CATMAT não sustenta a referência —
sem fonte nenhuma, ou mediana a mais de 20% do preço-alvo — e vem com as alternativas mais
compradas. Quem decide a troca é o oficial.

**Fontes de preço sem token:** painel de preços (`modulo-pesquisa-preco`) e, quando ele traz
menos de 3 fontes, as contratações homologadas da Lei 14.133 (`modulo-contratacoes`) entram
automaticamente como complemento — são compras públicas, valem como fonte governamental.

**Trilha de auditoria (IN 65/2021) — automática no modo `--abertos`:**
a planilha ganha a aba **FONTES** (uma linha por fonte consultada, com habilitada/desabilitada
e o motivo) e sai um `<planilha>_auditoria.json` ao lado. Alertas emitidos:
menos de 3 fontes habilitadas, nenhuma fonte governamental (SISRP/SISPP) e
mesma CATMAT servindo a itens com preços-alvo distantes (acima de 30% — pesquisa por bloco).
Compartilhar o mesmo item de pesquisa entre variantes de preço próximo (parafuso M2/M3/M4) é
correto e sai registrado como justificativa, não como alerta.

Lembrar: o preço-alvo vem do mercado (preço de internet x overprice); a CATMAT é só chave de
busca e pode ser similar; a especificação real do item é a do TR, nunca a da CATMAT.

---

## ETAPA 5 — Documentos do processo (DFD → ETP → TR)

Ordem: DFD → ETP → TR (com Anexo I = tabela de itens separada)

1. Ler a referência do documento (`dfd.md`, `etp.md`, `tr.md`) e `conteudo-json.md`.
2. **Redigir** o conteúdo em `conteudo_<doc>.json`: linguagem técnica e objetiva, de engenheiro
   e oficial de Marinha; especificação por desempenho; marca só como referência "ou equivalente".
3. Gerar e validar:
   ```bash
   python3 scripts/docs_processo.py etp conteudo_etp.json --planilha output/SRP_PROCESSO.xlsx
   python3 scripts/docs_processo.py tr  conteudo_tr.json  --planilha output/SRP_PROCESSO.xlsx
   ```
4. Corrigir todo **ERRO** (nada é gerado enquanto houver) e tratar os AVISOS
   (elemento omitido do ETP exige justificativa).
5. Entregar `<DOC>_campos.txt` (colar campo a campo no Compras.gov), `<DOC>.docx`
   e, no TR, `TR_AnexoI.xlsx/.csv`. Tudo sai marcado como RASCUNHO para revisão do oficial.

Formatação do .docx: Arial 12, cor preta/automática, margens 2 cm, sem cores ou preenchimentos.
Para compras.gov.br: texto plano, sem tabelas, sem símbolos especiais (o gerador converte).

---

## Referências disponíveis

references/mcp.md      — Mapa Comparativo de Preços: abas, cascata do preço, aprovação
references/pedido.md   — processamento do pedido, consolidação, itens genéricos
references/planilha.md — CATMAT, metodologia de preços, estrutura xlsx, embalagens
references/etp.md      — 13 elementos do ETP (IN 58/2022 art. 9º), exceções, checklist
references/conteudo-json.md — formato do JSON e chaves para docs_processo.py
references/tr.md       — estrutura TR, campos obrigatórios, checklist
references/dfd.md      — campos do DFD (Decreto 10.947/2022 art. 8º), PCA
references/checklist.md — conformidade e alertas críticos
references/normas.md   — legislação e formatação compras.gov.br

---

## Alertas automáticos

- Marca sem "ou equivalente" → viola art. 41, I, Lei 14.133/2021
- Menos de 3 fontes de preço → viola IN SEGES/ME 65/2021
- Capital social > 10% do valor → art. 69, III
- Prazo entrega < 5 dias úteis sem justificativa → restrição competitividade
- Token Bearer colado na conversa → verificar validade imediatamente (10 min)
