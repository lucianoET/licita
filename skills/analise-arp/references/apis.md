# APIs — PNCP e Contratos.gov.br

## PNCP — Endpoints de ARP (sem autenticação)

**Base URL**: `https://pncp.gov.br`

### Compra / Contratação

```
GET /api/pncp/v1/orgaos/{cnpj}/compras/{anoCompra}/{sequencialCompra}
```
Retorna metadados da compra: modalidade, objeto, datas, situação.

```
GET /api/consulta/v1/contratacoes/publicacao
    ?dataInicial=AAAAMMDD
    &dataFinal=AAAAMMDD
    &codigoModalidadeContratacao=6   (5=Pregão Lei 14133; 6=Pregão Lei 8666 legado)
    &pagina=1&tamanhoPagina=50
```
Busca por data de publicação. Filtrar por `cnpj` nos resultados se necessário.

### Itens

```
GET /api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens
    ?pagina=1&tamanhoPagina=500
```
Retorna todos os itens. Campos úteis:
- `numeroItem`, `descricao`, `unidadeMedida`, `quantidade`
- `valorUnitarioEstimado`, `valorTotal`
- `temResultado` — boolean; se false, item deserto
- `situacaoCompraItemNome` — "Homologado", "Deserto", "Cancelado"

### Resultados (preços homologados)

```
GET /api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens/{numeroItem}/resultados
```
Retorna lista (geralmente 1 item para SRP):
- `nomeRazaoSocialFornecedor`, `niFornecedor` (CNPJ sem formatação)
- `valorUnitarioHomologado`, `quantidadeHomologada`

### ATAs de Registro de Preços

```
GET /api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/atas
    ?pagina=1&tamanhoPagina=50
```
Retorna lista de ATAs:
- `sequencialAta`, `numeroAtaRegistroPreco`, `anoAta`
- `numeroControlePNCP` — ex: `00394502000144-1-019174/2024-000001`
- `dataAssinatura`, `dataVigenciaInicio`, `dataVigenciaFim`
- `cancelado` (boolean)

```
GET /api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/atas/{seqAta}/contratos
    ?pagina=1&tamanhoPagina=50
```
Contratos vinculados à ATA. **Nota**: frequentemente retorna 0 registros — empenhos ficam no SIAFI, não no PNCP.

```
GET /api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/atas/{seqAta}/partesenvolvidas
```
Órgãos gerenciadores e participantes.

### Parâmetros comuns

| Parâmetro | Descrição |
|---|---|
| `cnpj` | CNPJ sem formatação: `00394502000144` |
| `anoCompra` | Ano de 4 dígitos: `2024` |
| `sequencialCompra` | Sequencial da compra no PNCP: ex `19174` |
| `pagina` | Início em 1 |
| `tamanhoPagina` | Máx 500 para itens, 50 para ATAs |

---

## Contratos.gov.br — Scraping Autenticado

**Base URL**: `https://contratos.sistema.gov.br`

O sistema usa Laravel com sessão de cookie. Não tem API pública para execução.

### Autenticação

Requer cookie `contratosgovbr_session` (obtido com login via gov.br).

**Como obter no Firefox:**
1. Acessar `contratos.sistema.gov.br` logado
2. F12 → Storage → Cookies → `contratos.sistema.gov.br`
3. Copiar valor de `contratosgovbr_session`

**Validade**: ~8 horas de sessão ativa.

### Headers obrigatórios

```python
H = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)',
    'Accept': 'text/html,application/xhtml+xml,*/*',
    'Cookie': f'contratosgovbr_session={SESSION_COOKIE}',
    'Referer': 'https://contratos.sistema.gov.br/compras/{compra_id}/itens',
}
```

### Localizar compra_id

1. Acessar `contratos.sistema.gov.br/compras`
2. Buscar por número/ano do pregão e UASG
3. O `compra_id` aparece na URL: `.../compras/669924/...`

Para CMASM pregão 90028/2024: `compra_id = 669924`

### Endpoint de item individual

```
GET /compras/{compra_id}/itens/{item_id}/show
```

Retorna HTML com duas tabelas relevantes:

**Tabela "Unidades Participantes"** (filtrar por UASG `744030`):
- `Qtd. autorizada` → qtd_autorizada (com 5 casas decimais: `10,00000`)
- `Qtd. Saldo` → qtd_saldo

**Tabela "Fornecedores Homologados"**:
- Col 0: `CNPJ - Razão Social`
- Col 1: `Qtd. Homologada`
- Col 2: `Vlr. Unitário` ← **usar este para calcular valor pago**
- Col 3: `Vlr. Negociado` ← ⚠ é o TOTAL (qtd_hom × vlr_unit), NÃO unitário
- Col 4: `Qtd. Empenhada` ← quantidade efetivamente adquirida
- Col 5: botão de Ações (ignorar)

### Mapeamento item_num → item_id

Os IDs são sequenciais. Verificar os primeiros 5 itens para confirmar o offset:

```python
ITEM_ID_START = 6518846  # item 1 do pregão 90028/2024 CMASM
item_id = ITEM_ID_START + (item_num - 1)
```

Para outros pregões: acessar a URL do item 1 via lista (`/compras/{id}/itens`) e extrair o ID do link `/itens/{item_id}/show`.

### Rate limiting e robustez

```python
time.sleep(0.10)  # gentileza com o servidor (10 req/s)
# Retentativas com backoff para erros 500 (bug do servidor em alguns itens)
for tentativa in range(3):
    try: ...
    except HTTPError as e:
        if e.code == 500:
            time.sleep(3); continue
```

Processar em lotes de ~80 itens para evitar timeout da sessão de execução.

---

## Portal da Transparência (API)

**Base**: `https://api.portaldatransparencia.gov.br/api-de-dados`  
**Auth**: header `chave-api-dados: {API_KEY}`

### Endpoints disponíveis (nível básico de acesso)

```
GET /orgaos-siafi?pagina=1&tamanhoPagina=500    → lista órgãos SIAFI
GET /contratos?codigoOrgao=52131&ano=2025       → contratos (dados antigos, pré-2020)
GET /servidores?cpf={cpf}                       → dados de servidores
```

### Endpoints bloqueados (403) com chave básica

- `/empenhos` — exige chave de nível elevado
- `/despesas` — exige chave de nível elevado
- `/compras` — exige chave de nível elevado

Para obter chave completa: `portaldatransparencia.gov.br/api-de-dados` → login gov.br → solicitar acesso ampliado.

**Código SIAFI da Marinha**: `52131`  
**Código SIAFI Defesa (órgão superior)**: `52000`
