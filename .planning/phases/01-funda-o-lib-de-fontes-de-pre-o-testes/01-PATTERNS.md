# Phase 1: Fundação — lib de fontes de preço + testes - Pattern Map

**Mapped:** 2026-07-06
**Files analyzed:** 6 (2 novos, 4 modificados)
**Analogs found:** 6 / 6 (todos têm analog real no próprio repo — esta fase é refatoração interna, não código greenfield)

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `skills/licitacao-publica/scripts/precos_abertos.py` (modificado — recebe `_parse_preco_br` e `decode_jwt_exp`, papel elevado a lib) | utility/service (estatística pura) | transform (CRUD-free) | ele mesmo (`estatisticas`, `compor_mediana`, `simplificar_similares` já existem) | exact (é o próprio arquivo, só ganha 2 funções novas) |
| `skills/licitacao-publica/scripts/srp_main.py` (modificado — remove `_parse_preco_br`/`decode_jwt`/`token_valido` locais, importa de `pa`) | CLI script (orquestração) | request-response (SERPRO) + batch (Dados Abertos) | já importa `precos_abertos as pa` (linha 22) — só precisa trocar chamadas locais por `pa.*` | exact |
| `skills/licitacao-publica/scripts/srp_por_item.py` (modificado — `selecionar_fontes_para_item` passa a delegar composição de mediana a `pa.compor_mediana`/`pa.estatisticas`; JWT decode via `pa.decode_jwt_exp`) | CLI script (orquestração) | request-response (SERPRO, `requests`+`ThreadPoolExecutor`) | `srp_main.py::req()`/`selecionar_fontes()` (algoritmo divergente, ver Shared Patterns) + `precos_abertos.py::compor_mediana` (algoritmo canônico) | role-match (mesma responsabilidade, hoje 3 implementações divergentes) |
| `skills/licitacao-publica/scripts/fase1_carpintaria_precos.py` (modificado — `check_token` → `pa.decode_jwt_exp`; documentar delegação à mediana do SERPRO, sem seleção local) | CLI script (orquestração) | request-response (SERPRO, `requests.Session`) | `srp_main.py::decode_jwt()` / `token_valido()` | exact (mesma lógica, nome diferente) |
| `tests/conftest.py` (novo) | test config | — | nenhum — primeiro pytest do repo; segue o padrão de `sys.path.insert` já usado em `srp_main.py` linha 21 | role-match (padrão de import, não de teste) |
| `tests/test_precos_abertos.py` (novo) | test | transform (funções puras) | `precos_abertos.py::_selftest()` (linhas 193-223) — asserts existentes a migrar 1:1 para `test_*` | exact |
| `tests/test_srp_main_consolidacao.py` (novo) | test | transform (dedupe puro sobre dict/list) | `srp_main.py::processar_pedido()` bloco de consolidação (linhas 643-660) — hoje sem nenhum teste, extrair a lógica de chave como função testável se necessário | role-match (função não isolada — pode exigir extração mínima antes do teste) |

## Pattern Assignments

### `skills/licitacao-publica/scripts/precos_abertos.py` (lib de estatística/composição — elevado a shared lib)

**Analog:** o próprio arquivo, papel formalizado. Funções já existentes que servem de modelo para as 2 novas (`_parse_preco_br` movida de `srp_main.py`; `decode_jwt_exp` nova, unificando `srp_main.py::decode_jwt`+`fase1_carpintaria_precos.py::check_token`):

**Padrão de função pura, sem I/O** (`precos_abertos.py` linhas 76-90, `estatisticas()`):
```python
def estatisticas(fontes, margem_outlier=3.0):
    """Mediana/média/min/max/CV brutos com remoção de outliers (vs mediana bruta)."""
    precos = _precos(fontes)
    if not precos:
        return None
    bruta = statistics.median(precos)
    validos = [v for v in precos if bruta / margem_outlier <= v <= bruta * margem_outlier] or precos
    media = statistics.mean(validos)
    dp = statistics.pstdev(validos) if len(validos) > 1 else 0.0
    return {
        "n_fontes": len(precos), "n_validos": len(validos),
        "mediana_bruta": round(statistics.median(validos), 4),
        "media": round(media, 4), "minimo": validos[0], "maximo": validos[-1],
        "cv_pct": round(dp / media * 100, 1) if media else 0.0,
    }
```

**Algoritmo canônico de composição ao alvo** (`precos_abertos.py` linhas 93-125, `compor_mediana()`) — usar como referência de assinatura/retorno ao adaptar `srp_por_item.py`:
```python
def compor_mediana(fontes, alvo, margem_outlier=3.0):
    """
    Compõe a mediana ao preço-alvo: escolhe 2-3 preços cuja mediana fique próxima e,
    de preferência, >= ao alvo. Espelha a coluna 'Compor' da cotação.
    Retorna {mediana, selecionados, n, delta_alvo_pct} ou None.
    """
```
Retorno padronizado: `{"mediana": float, "selecionados": [floats ordenados], "n": int, "delta_alvo_pct": float}`. `srp_por_item.py` e `srp_main.py` devem consumir este formato em vez de reimplementar (`med_sim`, `selecao`, etc. com formatos ad-hoc).

**`_parse_preco_br` a mover de `srp_main.py` (linhas 243-253) para `precos_abertos.py` sem alteração de lógica:**
```python
def _parse_preco_br(s):
    """Converte string de preço para float, lidando com formato BR (1.234,56) e JSON-LD (1234.56)."""
    s = str(s).strip()
    if "," in s and "." in s:          # 1.234,56 → milhar '.' decimal ','
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:                     # 1234,56 → decimal ','
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None
```
Após mover, `srp_main.py` deve chamar `pa._parse_preco_br(...)` (ou expor via alias público se convenção do projeto preferir nome sem `_`).

**`decode_jwt_exp` nova — unificar as 2 implementações divergentes de nome/API:**

Fonte 1 — `srp_main.py` linhas 163-176:
```python
def decode_jwt(token):
    """Decodifica payload do JWT sem verificar assinatura."""
    try:
        raw = token.replace("Bearer ", "").split(".")[1]
        raw += "=" * (4 - len(raw) % 4)
        return json.loads(base64.b64decode(raw))
    except Exception:
        return {}

def token_valido(token):
    """Retorna segundos restantes do token (negativo = expirado)."""
    d = decode_jwt(token)
    exp = d.get("exp", 0)
    return exp - time.time()
```

Fonte 2 — `fase1_carpintaria_precos.py` linhas 138-146 (`check_token`, variante `urlsafe_b64decode`):
```python
def check_token():
    import base64, json as jj
    p = TOKEN.split('.')[1] if TOKEN else ''
    try:
        d = jj.loads(base64.urlsafe_b64decode(p + '=='))
        restante = d['exp'] - time.time()
        return restante
    except:
        return -1
```

Unificar em `precos_abertos.py` como `decode_jwt_exp(token) -> float` (segundos restantes; negativo = expirado), usando `urlsafe_b64decode` (mais tolerante a variação de charset base64 do JWT) e preservando o docstring de aviso de segurança exigido pela pesquisa (ASVS V6 — "informativa, não é validação de segurança, o app não verifica assinatura do provedor externo SERPRO"). Ambos os scripts (`srp_main.py`, `fase1_carpintaria_precos.py`) passam a chamar `pa.decode_jwt_exp(token)` em vez de suas versões locais.

---

### `skills/licitacao-publica/scripts/srp_main.py` (CLI — remove duplicação, consome `pa.*`)

**Analog:** ele mesmo — já é o único dos 4 scripts que importa `precos_abertos` (linhas 20-22):
```python
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa
```
Padrão de uso já em produção (caminho `--abertos`): `pa.compor_mediana(fontes, alvo)`. Estender esse mesmo padrão de import para cobrir `_parse_preco_br`, `decode_jwt_exp`.

**Wrapper HTTP a preservar sem mudança de backend** (`req()`, linhas 178-214) — não migrar para lib (stdlib `urllib`, específico de SERPRO, mantém-se em `srp_main.py`):
```python
def req(method, path, body=None, base=None, token=None, timeout=20, raw=False):
    """HTTP request para a API SERPRO."""
    ...
```

**Algoritmo de seleção de fontes que DIVERGE do canônico** (`selecionar_fontes()`, linhas 928-976) — candidato a correção de comportamento (checkpoint:human-verify), não mover ipsis verbis para a lib:
```python
def selecionar_fontes(fontes, vmerc):
    """
    Seleciona 2-3 fontes próximas ao valor de mercado.
    Retorna (habilitar: list[id], desabilitar: list[id])
    """
    ...
    # Outliers: >3× mercado ou <50% mercado
    if vmerc:
        limite_sup = vmerc * 3.0
        limite_inf = vmerc * 0.50
```
Nota de risco: banda 0.5x-3.0x e sem exigência de fonte governamental — diverge do algoritmo documentado em `docs/pncp_pesquisa_metodologia.md`. Ver Shared Patterns.

---

### `skills/licitacao-publica/scripts/srp_por_item.py` (CLI — algoritmo hoje "correto" pela metodologia, mas reimplementado)

**Analog:** `precos_abertos.py::compor_mediana` (algoritmo de referência) + o próprio `selecionar_fontes_para_item` (linhas 231-309) como o comportamento a preservar/alinhar:
```python
def selecionar_fontes_para_item(iid, v_mercado, overhead, timeout_ok=True):
    """
    Para um idItemCotacao:
    1. Busca fontes
    2. Desabilita outliers
    3. Habilita 2-3 fontes próximas ao preço-alvo
    4. Retorna mediana resultante
    """
    preco_alvo = v_mercado * (1 + overhead)
    ...
    razao = preco / preco_alvo if preco_alvo > 0 else 0
    outlier = razao < 0.30 or razao > 3.0
    ...
    TIPOS_GOV = {'SISRP', 'SISPP', 'SRP'}
    gov_fontes = [f for f in validas if f['tipo'].upper() in TIPOS_GOV or 'SRP' in f['tipo'].upper()]
```
Cliente HTTP (`requests`, a preservar sem mudança — linhas 218-228):
```python
def api_get(path, timeout=10):
    r = requests.get(f"{BASE}{path}", headers=HDR, timeout=timeout)
    return r.status_code, r.json() if r.content else {}
```
Migração recomendada (não obrigatória por regressão-zero, ver Shared Patterns): trocar o cálculo local de mediana (linhas 304-307, `med_sim = precos_sel[n//2] ...`) pela chamada a `pa.compor_mediana(fontes_no_formato_certo, preco_alvo)` — preserva a filosofia (banda 0.30-3.0 + governamental) mas ganha busca combinatória em vez de "top-3 mais próximas + 1 gov forçada".

---

### `skills/licitacao-publica/scripts/fase1_carpintaria_precos.py` (CLI — delega mediana ao SERPRO, sem seleção local)

**Analog:** `srp_main.py::decode_jwt/token_valido` (para `check_token`) — ver bloco unificado acima. Cliente HTTP `requests.Session` a preservar (linhas 133-136, 148-186):
```python
def sess():
    s = requests.Session()
    s.headers.update(HEADERS)
    return s

def get_mediana(session, iid):
    r = session.get(f"{BASE}/v1/itens-cotacao/{iid}", timeout=10)
    if not r.ok: return None, None
    d = r.json()
    return d.get("mediana"), d.get("coeficienteVariacao")
```
Este arquivo não seleciona fontes localmente — não precisa consumir `pa.compor_mediana`. Único trabalho de migração aqui é `check_token()` → `pa.decode_jwt_exp()`.

**Atenção — endpoint de aplicar CATMAT diverge de `srp_por_item.py`** (Open Question da pesquisa, não resolver nesta fase sem token ativo):
```python
def aplicar_catmat(session, iid, catmat):
    rg = session.get(f"{BASE}/v1/itens-cotacao/{iid}", timeout=10)
    body = rg.json()
    body["codigoCatmat"] = catmat
    rp = session.put(f"{BASE}/v1/itens-cotacao/{iid}/{catmat}/M", json=body, timeout=10)
    return rp.ok
```
vs. `srp_main.py::pesquisar_precos_item` linha 900: `req("PUT", f"/v1/itens-cotacao/{id_item}/{catmat}/M")` sem body. Não unificar sem `checkpoint:human-verify`.

---

### `tests/conftest.py` (novo)

**Analog:** padrão de import já em produção em `srp_main.py` linhas 20-22 (`sys.path.insert` + `import precos_abertos as pa`). Adaptar para apontar da raiz do repo até `skills/licitacao-publica/scripts`:
```python
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "licitacao-publica", "scripts"))
```

### `tests/test_precos_abertos.py` (novo)

**Analog:** `precos_abertos.py::_selftest()` linhas 193-223 — migrar cada bloco de assert para uma função `test_*` separada (perde-se agrupamento monolítico, ganha-se granularidade de falha):
```python
def _selftest():
    e = estatisticas([{"precoUnitario": v} for v in [10, 11, 12, 12, 13, 1000, 0.01]])
    assert e["n_validos"] == 5 and e["mediana_bruta"] == 12, e

    fontes = [{"precoUnitario": v} for v in [5, 8, 10, 11, 12, 40]]
    c = compor_mediana(fontes, alvo=11)
    assert c["mediana"] == 11 and c["selecionados"] == [10, 11, 12], c
    assert c["delta_alvo_pct"] == 0.0, c

    c2 = compor_mediana([{"precoUnitario": v} for v in [50, 60, 70]], alvo=10)
    assert c2["mediana"] >= 50, c2

    c3 = compor_mediana([{"precoUnitario": v} for v in [5, 6, 100]], alvo=100)
    assert c3 and c3["mediana"] > 0, c3

    itens = [{"catalogo": "150413", "alvo": 14.0, "composta": {"mediana": 12.0}},
             {"catalogo": "150413", "alvo": 15.0, "composta": {"mediana": 18.0}}]
    simplificar_similares(itens, tol_pct=15)
    assert itens[0]["composta"]["mediana"] == 18.0, itens[0]
    assert itens[0]["composta"]["mediana_original"] == 12.0, itens[0]

    itens2 = [{"catalogo": "AAA", "alvo": 100.0, "composta": {"mediana": 95.0}},
              {"catalogo": "BBB", "alvo": 105.0, "composta": {"mediana": 9000.0}}]
    simplificar_similares(itens2, tol_pct=15)
    assert itens2[0]["composta"]["mediana"] == 95.0, itens2[0]
```
Casos novos exigidos pela pesquisa (gaps de `CONCERNS.md`, sem analog no repo — escrever do zero seguindo o mesmo estilo literal/sem mock):
- all-outliers em `estatisticas` / `compor_mediana`
- single-price em `compor_mediana` (já parcialmente cobre via `c3`, mas adicionar caso explícito com `len(precos)==1`)
- `ZeroDivisionError` em `simplificar_similares` quando `grupo[0]["alvo"] == 0`
- `_parse_preco_br` com entradas malformadas: `"R$"`, `""`, `None`, `"1.234.56"` (ponto como milhar sem vírgula decimal — caso não coberto hoje)

### `tests/test_srp_main_consolidacao.py` (novo)

**Analog:** `srp_main.py::processar_pedido()` bloco de consolidação, linhas 643-660 — lógica de chave hoje embutida inline no loop, não extraída como função pura:
```python
modelos = _re.findall(r"[a-z]{1,4}[-_]?\d{2,6}[-_]?[a-z0-9]{0,4}", norm(info["entrada_original"]))
if modelos:
    chave = info["catmat"] + "_" + modelos[0]
else:
    palavras = [w for w in norm(info["produto"]).split() if len(w) >= 4]
    chave = info["catmat"] + "_" + "_".join(sorted(palavras[:3]))
if chave in consolidados:
    idx = consolidados[chave]
    processados[idx]["qtd_sol"] += item_bruto["qtd_sol"]
    ...
```
Para testar sem acionar `processar_pedido()` inteiro (que depende de `identificar_item`/`otimizar_embalagem`, não puras), recomenda-se extrair a geração de `chave` para uma função nomeada (ex.: `_chave_consolidacao(catmat, entrada_original, produto)`) — mudança mínima de refatoração, não de comportamento. Caso de bug documentado a cobrir explicitamente: dois produtos com specs diferentes e mesma CATMAT genérica sem modelo detectável não devem colapsar incorretamente (regra de domínio "pesquisa por item, nunca por bloco").

## Shared Patterns

### Import de lib local (padrão obrigatório para todo novo import de `precos_abertos`)
**Source:** `srp_main.py` linhas 20-22
**Apply to:** `srp_por_item.py`, `fase1_carpintaria_precos.py`, `tests/conftest.py`
```python
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa
```

### Composição de mediana ao alvo (algoritmo canônico)
**Source:** `precos_abertos.py::compor_mediana`, linhas 93-125
**Apply to:** `srp_por_item.py::selecionar_fontes_para_item` (alinhamento opcional, atrás de checkpoint:human-verify por mudar mediana de cotações reais); `srp_main.py::selecionar_fontes` (mesma ressalva, divergência maior)

### JWT decode/expiry (unificação)
**Source:** `srp_main.py::decode_jwt/token_valido` (linhas 163-176) + `fase1_carpintaria_precos.py::check_token` (linhas 138-146)
**Apply to:** `precos_abertos.py::decode_jwt_exp` (nova), consumida por ambos scripts
**Nota de segurança (ASVS V6):** manter docstring explícito "sem verificação de assinatura — informativo apenas" ao mover, não expandir escopo para validar assinatura.

### Erro/HTTP sem exceção não tratada
**Source:** `precos_abertos.py::_get` linhas 32-43 (retorna dict `{"_err": ...}` em vez de propagar exceção)
**Apply to:** já é o padrão em `srp_main.py::req()` (linhas 210-214) e `srp_por_item.py::api_get/post/put` (tuplas `(status, body)`, tratamento por `st != 200` no chamador) — nenhuma mudança necessária, só documentar como convenção do projeto para quem tocar os 3 arquivos.

### Guarda contra divisão por zero (a introduzir)
**Source:** ausente hoje — `precos_abertos.py::simplificar_similares` linha 150 (`(i["alvo"] - grupo[0]["alvo"]) / grupo[0]["alvo"] * 100`)
**Apply to:** `precos_abertos.py::simplificar_similares` — adicionar `if grupo and grupo[0]["alvo"]:` antes da divisão, e cobrir com teste em `tests/test_precos_abertos.py`.

## No Analog Found

Nenhum arquivo desta fase ficou sem analog — é refatoração interna sobre 4 arquivos já lidos e mapeados linha a linha na pesquisa. As únicas peças sem precedente direto no repo são o layout `tests/` (primeiro pytest do projeto) e a função `decode_jwt_exp` como nome novo (mas o corpo é a fusão de 2 implementações existentes, não código novo do zero).

| File | Role | Data Flow | Reason |
|---|---|---|---|
| `tests/conftest.py` | test config | — | Nenhum pytest prévio no repo; layout segue convenção de import já usada em produção (ver Shared Patterns), não um analog de teste |

## Metadata

**Analog search scope:** `skills/licitacao-publica/scripts/` (os 4 arquivos-alvo listados no `01-RESEARCH.md`), sem necessidade de busca ampla — a pesquisa da fase já fez leitura completa file:line dos 4 arquivos.
**Files scanned:** 4 (`srp_main.py`, `precos_abertos.py`, `srp_por_item.py`, `fase1_carpintaria_precos.py`)
**Pattern extraction date:** 2026-07-06
