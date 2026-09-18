---
name: analise-arp
description: |
  Especialista em análise e monitoramento de execução de Atas de Registro de Preços (ARP) do governo federal brasileiro. Acionar SEMPRE que o usuário mencionar: execução de ARP, execução de SRP, quanto foi comprado de um pregão, saldo de ata, quantidade empenhada, itens fornecidos, total gasto em pregão, execução financeira de contrato, monitoramento de ata, saldo disponível na ata, itens já entregues, compras efetivas realizadas, empenhos de SRP, status de fornecimento, extração de dados do Contratos.gov.br, análise de pregão já homologado, ou qualquer pergunta sobre o que foi efetivamente adquirido a partir de um processo licitatório existente. Cobre o ciclo completo pós-homologação: PNCP → ATAs → Contratos.gov.br → planilha de execução com KPIs financeiros e físicos.
---

# Skill: Análise de Execução de ARP — CMASM / Marinha do Brasil

## Contexto e Escopo

Esta skill cobre a **fase pós-homologação** do ciclo licitatório:

```
Pregão homologado → ATAs assinadas → Empenhos → Fornecimento
       ↑                   ↑               ↑
    PNCP API         PNCP + Contratos    Contratos.gov.br
```

A skill `licitacao-publica` cobre a fase pré-contrato. Esta skill começa onde aquela termina.

---

## Identificação do Processo

O usuário pode fornecer qualquer combinação de:
- Número do pregão + ano (ex: `90028/2024`)
- UASG (ex: `744030`)
- Número de controle PNCP (ex: `00394502000144-1-019174/2024`)
- ID interno do Contratos.gov.br (ex: `669924`)

**CNPJ da CMASM**: `00394502000144`  
**UASG da CMASM**: `744030`

---

## Fontes de Dados — Hierarquia

| Fonte | O que tem | Acesso |
|---|---|---|
| **Compras Dados Abertos** `modulo-arp` | Qtd homologada, qtd **empenhada e saldo reais**, valor, fornecedor | **Público, sem auth** |
| PNCP API | Itens, quantidades homologadas, fornecedores, preços, ATAs | Público, sem auth |
| Contratos.gov.br | Qtd. autorizada/empenhada via HTML | Requer cookie de sessão (legado) |
| Portal da Transparência | Empenhos detalhados por ND/PI | Requer API key nível elevado |

**Regra**: a execução completa (homologado + empenhado + saldo) sai do **Dados Abertos sem token nem cookie**
— use `scripts/arp_abertos.py`. O scraper de cookie (`scripts/scraper_execucao_pregao90028.py`) virou legado.
Ver `references/apis.md` e `docs/apis_governo.md` para endpoints completos.

### Caminho rápido (sem autenticação)

```bash
python3 scripts/arp_abertos.py --uasg 744030 --ano 2024 --json execucao.json
# → atas, itens, homologado/empenhado/saldo, % executado financeiro
```

Junta `modulo-arp/2_consultarARPItem` (valor, fornecedor, qtd homologada) com
`modulo-arp/4_consultarEmpenhosSaldoItem` (empenho/saldo real) por (ata, item). Saldo = registrada − empenhada.

### Adesões (caronas) por item

```bash
python3 scripts/arp_abertos.py --uasg 744030 --ano 2024 --adesoes --json execucao.json
# → qtd_aderida, valor_aderido, pct_aderido e alertas por item
```

Acrescenta `modulo-arp/5_consultarAdesoesItem` (uma consulta por item) e confere os limites da
**Lei 14.133/2021, art. 86**: §4º até **50%** do quantitativo registrado por órgão aderente e
§5º até o **dobro (200%)** no total. Estouro vira alerta em `alertas_adesao`.

> **Coleta incompleta.** O Dados Abertos limita rajadas (HTTP 429). O script repete respeitando a
> espera anunciada; se mesmo assim faltar página, imprime **COLETA INCOMPLETA**, lista as falhas e
> grava `coleta_incompleta: true` no JSON. Nesse caso os totais **não** são a execução real — repita
> a coleta antes de usar os números em qualquer relatório ou justificativa.

---

## Fluxo Principal

### Passo 1 — Localizar a compra no PNCP

```python
# Buscar pelo número de controle PNCP
GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{anoCompra}/{sequencialCompra}

# Buscar todos os itens homologados (paginado, max 500/página)
GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{anoCompra}/{sequencialCompra}/itens
    ?pagina=1&tamanhoPagina=500

# Para cada item com temResultado=true, buscar resultado homologado
GET .../itens/{numeroItem}/resultados
    → campos: nomeRazaoSocialFornecedor, niFornecedor,
              valorUnitarioHomologado, quantidadeHomologada
```

**Campos críticos dos itens:**
- `descricao`, `unidadeMedida`, `quantidade`
- `valorUnitarioEstimado`, `valorTotal` (estimado)
- `temResultado` → se false, item foi deserto/cancelado
- **NÃO confundir** `valorUnitarioHomologado` com total

### Passo 2 — Buscar ATAs registradas no PNCP

```python
GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{anoCompra}/{sequencialCompra}/atas
    ?pagina=1&tamanhoPagina=50
    → campos: sequencialAta, numeroAtaRegistroPreco, numeroControlePNCP,
              dataAssinatura, dataVigenciaInicio, dataVigenciaFim, cancelado
```

### Passo 3 — Execução real via Contratos.gov.br

Requer `contratosgovbr_session` cookie (o usuário deve fornecer).  
Ver `references/contratos-govbr.md` para o procedimento completo de scraping.

**Endpoint da lista de itens** (autenticado):
```
GET https://contratos.sistema.gov.br/compras/{compra_id}/itens
    → página HTML com DataTable; IDs dos itens na URL de cada /show
```

**Endpoint por item** (autenticado):
```
GET https://contratos.sistema.gov.br/compras/{compra_id}/itens/{item_id}/show
    → tabela "Unidades Participantes": Qtd. autorizada, Qtd. Saldo
    → tabela "Fornecedores Homologados": Qtd. Empenhada, Vlr. Unitário, Vlr. Negociado*
```

**⚠ ARMADILHA CRÍTICA — Vlr. Negociado:**  
O campo "Vlr. Negociado" no Contratos.gov.br é o **valor total** da ATA (qtd_hom × vlr_unit), NÃO o preço unitário negociado. Para calcular valor pago: `qtd_empenhada × vlr_unitario`.

**Mapeamento de IDs**: os IDs de item no Contratos.gov.br são sequenciais. Para o pregão 90028/2024 CMASM, o item 1 tem ID `6518846`. Itens subsequentes: `6518846 + (item_num - 1)`. Validar os 5 primeiros antes de extrapolar.

### Passo 4 — Gerar planilha de execução

Ver `references/planilha.md` para estrutura completa das 3 abas.

**KPIs obrigatórios:**
- Valor Homologado Total
- Valor Empenhado (Pago) Total = Σ (qtd_emp × vlr_unit)
- Saldo disponível = Homologado − Empenhado
- Execução financeira % = Empenhado / Homologado
- Execução física % = qtd_empenhada / qtd_autorizada

---

## Tratamento de Casos Especiais

**Item sem resultado (deserto)**: `temResultado = false` → Vlr. Hom. = 0, excluir do total executado.

**Erro HTTP 500 no Contratos.gov.br**: alguns itens retornam 500 (bug do servidor). Preencher com dados do PNCP (preço unitário) e marcar `qtd_empenhada = N/D`. Não computar no total.

**PNCP sem CNPJ do fornecedor**: campo `catalogoCodigoItem` (CATMAT) é null ~95% das vezes. O campo `cnpj_fornecedor` vem do endpoint `/resultados`, não do item base.

**ARP multi-órgão (SRP com participantes)**: o Contratos.gov.br mostra "Qtd. autorizada" separada por UASG. Filtrar sempre pela UASG `744030` (CMASM gerenciadora) na tabela "Unidades Participantes".

---

## Referências

- `references/apis.md` — Endpoints PNCP e Contratos.gov.br com exemplos completos
- `references/contratos-govbr.md` — Procedimento de scraping autenticado
- `references/planilha.md` — Estrutura e fórmulas da planilha de execução
- `references/kpis.md` — Definições e fórmulas dos KPIs de execução
