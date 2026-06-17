# Contratos.gov.br — Procedimento de Scraping

## Visão Geral

O Contratos.gov.br (Laravel/DataTables) não tem API pública para execução.
O scraping é item-a-item via `/compras/{id}/itens/{item_id}/show`.

---

## Código Completo — Coleta e Parse

```python
import urllib.request, re, json, time

BASE = 'https://contratos.sistema.gov.br'
SESSION_COOKIE = '...'  # fornecido pelo usuário

H = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)',
    'Accept': 'text/html,*/*',
    'Cookie': f'contratosgovbr_session={SESSION_COOKIE}',
    'Referer': f'{BASE}/compras/{COMPRA_ID}/itens',
}

def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s)).strip()

def parse_item(html, item_num):
    """
    Extrai dados de execução da página /show de um item.
    Retorna dict com os campos abaixo.
    """
    r = {
        'item_num': item_num,
        'cnpj_fornecedor': '',
        'fornecedor': '',
        'qtd_autorizada': None,   # da tabela Unidades Participantes (UASG 744030)
        'qtd_saldo': None,        # da tabela Unidades Participantes
        'qtd_homologada': None,   # da tabela Fornecedores Homologados, col 1
        'vlr_unitario': None,     # da tabela Fornecedores Homologados, col 2 ← USAR ESTE
        'vlr_negociado_total': None,  # col 3 = qtd_hom × vlr_unit (NÃO é unitário!)
        'qtd_empenhada': None,    # da tabela Fornecedores Homologados, col 4
    }

    # ── Tabela Unidades Participantes ───────────────────────────────────
    ub = re.search(r'Unidades\s*Participantes.*?</table>', html, re.DOTALL | re.IGNORECASE)
    if ub:
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>', ub.group(0), re.DOTALL):
            cells = [clean(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)]
            # Filtrar linha do CMASM (UASG 744030)
            if any('744030' in c or 'CMASM' in c.upper() for c in cells):
                # Qtd. autorizada e saldo têm 5 casas decimais: "10,00000"
                nums = re.findall(r'([\d]+[,\.][\d]{5})', ' '.join(cells))
                if len(nums) >= 2:
                    r['qtd_autorizada'] = float(nums[0].replace(',', '.'))
                    r['qtd_saldo']      = float(nums[1].replace(',', '.'))

    # ── Tabela Fornecedores Homologados ────────────────────────────────
    fb = re.search(r'Fornecedores\s*Homologados.*?</table>', html, re.DOTALL | re.IGNORECASE)
    if fb:
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>', fb.group(0), re.DOTALL):
            cells = [clean(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)]
            if len(cells) >= 5:
                cm = re.search(r'(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})', cells[0])
                if cm:
                    r['cnpj_fornecedor'] = cm.group(1)
                    r['fornecedor'] = re.sub(
                        r'\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\s*-?\s*', '', cells[0]
                    ).strip()
                    for i, key in enumerate(
                        ['qtd_homologada', 'vlr_unitario', 'vlr_negociado_total', 'qtd_empenhada'], 1
                    ):
                        try:
                            vs = re.sub(r'[^\d,\.]', '', cells[i])
                            r[key] = float(vs.replace(',', '.')) if vs else None
                        except Exception:
                            pass
    return r


def scrape_all_items(compra_id, item_id_start, n_itens):
    """
    Scrape de todos os itens em lotes de 80.
    Retorna lista de dicts.
    """
    results = []
    for item_num in range(1, n_itens + 1):
        item_id = item_id_start + item_num - 1
        url = f'{BASE}/compras/{compra_id}/itens/{item_id}/show'
        try:
            req = urllib.request.Request(url, headers=H)
            res = urllib.request.urlopen(req, timeout=20)
            html = res.read().decode('utf-8', errors='replace')
            d = parse_item(html, item_num)
            results.append(d)
        except urllib.error.HTTPError as e:
            if e.code == 500:
                # Bug do servidor em alguns itens — preencher com None
                results.append({
                    'item_num': item_num, 'qtd_empenhada': None,
                    'qtd_saldo': None, 'qtd_autorizada': None,
                    'vlr_unitario': None, 'fornecedor': 'ERRO_500',
                    'cnpj_fornecedor': '', 'qtd_homologada': None,
                    'vlr_negociado_total': None,
                })
            else:
                raise
        time.sleep(0.10)
    return results
```

---

## Cálculo Correto do Valor Pago

```python
# CORRETO ✓
valor_pago_item = qtd_empenhada × vlr_unitario

# ERRADO ✗ (vlr_negociado_total é o total da ATA, não o preço unitário)
valor_pago_item = qtd_empenhada × vlr_negociado_total
```

**Verificação rápida** para os primeiros 5 itens:
```python
# Se qtd_hom × vlr_unit ≈ vlr_negociado_total → vlr_negociado é TOTAL (padrão)
assert abs(qtd_hom * vlr_unit - vlr_neg) < 0.02
```

---

## Localizar compra_id para qualquer pregão

```python
# Login autenticado necessário
url = 'https://contratos.sistema.gov.br/compras'
# Filtrar por: numero=90028, ano=2024, uasg=744030
# O compra_id aparece na URL ao clicar em "Visualizar"
# Ex: /compras/669924/show → compra_id = 669924
```

Para encontrar o item_id_start:
```python
# Acessar a lista de itens e extrair ID do item 1
url = f'https://contratos.sistema.gov.br/compras/{compra_id}/itens'
# HTML contém links: /compras/{id}/itens/{item_id}/show
# Primeiro ID encontrado = item_id_start
```

---

## Referência — Pregão 90028/2024 CMASM

| Campo | Valor |
|---|---|
| UASG | 744030 |
| CNPJ | 00394502000144 |
| `compra_id` Contratos.gov.br | 669924 |
| `item_id_start` (item 1) | 6518846 |
| Total de itens | 241 |
| ATAs assinadas | 36 (09/06/2025) |
| Vigência das ATAs | 09/06/2025 → 09/06/2026 |
| PNCP sequencial | 19174 |
