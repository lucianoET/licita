---
phase: 01-funda-o-lib-de-fontes-de-pre-o-testes
reviewed: 2026-07-07T02:59:44Z
depth: standard
files_reviewed: 7
files_reviewed_list:
  - skills/licitacao-publica/scripts/precos_abertos.py
  - skills/licitacao-publica/scripts/srp_main.py
  - skills/licitacao-publica/scripts/srp_por_item.py
  - skills/licitacao-publica/scripts/fase1_carpintaria_precos.py
  - tests/conftest.py
  - tests/test_precos_abertos.py
  - tests/test_srp_main_consolidacao.py
findings:
  critical: 1
  warning: 7
  info: 6
  total: 14
status: issues_found
---

# Phase 01: Code Review Report

**Reviewed:** 2026-07-07T02:59:44Z
**Depth:** standard
**Files Reviewed:** 7
**Status:** issues_found

## Summary

Revisão adversarial da migração para `precos_abertos.py` como lib compartilhada + primeira suíte pytest. Verificação executada (não apenas leitura): `pytest` roda **29/29 verde** no `.venv`, e os selftests de `precos_abertos.py` e `srp_main.py` passam.

**Focos pedidos — veredito:**

1. **Migração `pa.*`:** todas as chamadas conferem com as assinaturas da lib (`pa._parse_preco_br`, `pa.decode_jwt_exp`, `pa.coletar_precos`, `pa.compor_mediana`, `pa.estatisticas`, `pa.simplificar_similares`). O comportamento de `_parse_preco_br` foi preservado 1:1 (código movido, não reescrito). `decode_jwt_exp` é uma *melhoria* sobre os predecessores: o antigo `srp_main.decode_jwt` usava `base64.b64decode` (não-urlsafe, falharia em payloads JWT com `-`/`_`) e padding bugado (`4 - len%4` adiciona `====` quando `len%4==0`); o antigo `check_token` de fase1 usava `p + '=='`. A versão unificada usa `urlsafe_b64decode` + `-len(raw) % 4`, correto. **Porém** a delegação de `srp_por_item.py` a `pa.compor_mediana` introduziu uma divergência semântica real (WR-01).
2. **Guarda de zero-division** (`simplificar_similares`, commit 288a597): correta. O filtro `com = [i for i in itens if i.get("alvo") ...]` já exclui alvo falsy, e a guarda `grupo[0].get("alvo")` é defesa-em-profundidade redundante mas inofensiva. O teste `test_simplificar_alvo_zero_nao_lanca_zerodivision` trava os dois caminhos. Sem regressão.
3. **Suíte de testes:** cobertura fiel ao `_selftest()` + bordas reais; os testes de caracterização (gap de consolidação M6/M8, `"1.234.56"`) estão corretamente marcados como comportamento fixado, não endosso. Lacunas menores em IN-02 e IN-06.

Foram encontrados 1 defeito crítico (crash em caminho de erro comum de `srp_por_item.py`), 7 warnings (1 introduzido pela migração, demais pré-existentes nos arquivos em escopo) e 6 itens informativos. Known issues documentados (STATE hardcoded `/home/claude/` + execução em nível de módulo; `decode_jwt_exp` sem validação de assinatura) **não** foram re-reportados.

## Critical Issues

### CR-01: `srp_por_item.py` — crash `TypeError` no print quando `med` é `None` (qualquer status de erro aborta o lote)

**File:** `skills/licitacao-publica/scripts/srp_por_item.py:415`
**Issue:** O f-string do loop principal formata `med` incondicionalmente:
```python
print(f"[{idx+1:03d}] {flag} {status:15} | alvo:R${teto:>8.2f} | med:{'R$'+f'{med:.2f}':>10} | ...")
```
Quando `processar_item` retorna status `SEM_FONTES`, `SEM_FONTES_VALIDAS`, `ERRO_INSERT` ou `ERRO_FONTES`, `med` é `None` e `f'{None:.2f}'` lança `TypeError: unsupported format string passed to NoneType.__format__` (reproduzido). Como o estado só é salvo a cada 5 itens (linha 419), o crash perde até 4 itens de progresso e aborta todo o lote. `SEM_FONTES` é um resultado rotineiro (CATMAT sem preços homologados), então o caminho é comumente alcançável. A migração ainda ampliou a superfície: agora `med_sim` pode ser `None` com status `"OK"` quando `pa.compor_mediana` retorna `None` (ex.: `preco_alvo` falsy), coisa que o cálculo local antigo nunca produzia. Pré-existente no print, mas é crash com perda de progresso → crítico.
**Fix:**
```python
med_str = f"R${med:.2f}" if med is not None else "—"
print(f"[{idx+1:03d}] {flag} {status:15} | alvo:R${teto:>8.2f} | med:{med_str:>10} | "
      f"{'OK' if razao and 0.5<=razao<=1.5 else 'REVISAR' if razao else '---'} | {desc[:35]}")
```

## Warnings

### WR-01: `srp_por_item.py` — mediana composta localmente diverge do conjunto de fontes habilitado na API (introduzido na migração, commit acbb288)

**File:** `skills/licitacao-publica/scripts/srp_por_item.py:301-317`
**Issue:** O código habilita na API SERPRO **todas** as `selecionadas` (até 3 fontes, linhas 302-306) e depois compõe a mediana com `pa.compor_mediana`, que pode escolher um **subconjunto de 2** delas. Reproduzido: fontes `[10, 11, 12]` habilitadas, alvo `11.5` → `pa.compor_mediana` retorna `{'mediana': 11.5, 'selecionados': [11, 12], 'n': 2}`, mas a mediana real da cotação (3 fontes habilitadas) é `11.0`. O resultado `composta["selecionados"]` nunca é aplicado de volta à API (a fonte excluída da composição continua habilitada), e o retorno mistura os dois mundos: `med_sim` vem da composição (2 fontes) enquanto `n_fontes = len(selecionadas)` (3). No PASSO 5 a mediana da API sobrescreve `med` quando presente, mas se `mdata` não trouxer `mediana`, o estado grava um valor que **não corresponde** ao que está registrado na cotação — em contexto de conformidade (IN 65/2021) o artefato oficial é a cotação, não o JSON local.
**Fix:** Alinhar a API à composição — após `composta = pa.compor_mediana(...)`, desabilitar as fontes de `selecionadas` cujo preço não está em `composta["selecionados"]` (via `PUT .../itens-cotacao-fonte/{fid}` body `false`) e retornar `composta["n"]` como `n_fontes`. Alternativa mínima: compor sobre `validas` (não sobre `selecionadas`) e derivar a habilitação da própria composição.

### WR-02: `srp_main.py` — ramo morto: `"abraçadeira" in entrada_norm` nunca é verdadeiro (template de descrição técnica inalcançável)

**File:** `skills/licitacao-publica/scripts/srp_main.py:473`
**Issue:** `entrada_norm` vem de `norm()`, que remove acentos (`"Abraçadeira"` → `"abracadeira"`, verificado em runtime). O teste usa o literal acentuado — e duplicado:
```python
if "abraçadeira" in entrada_norm or "abraçadeira" in entrada_norm:
```
A condição é sempre `False`, o template de descrição de abraçadeira é código morto e o item cai na descrição genérica ("Especificações a confirmar..."), que exige revisão manual antes do edital. O `or X or X` idêntico também indica que a segunda condição deveria ser outra coisa.
**Fix:**
```python
if "abracadeira" in entrada_norm:
```
(e remover a segunda condição duplicada). Mesma classe de bug em potencial em qualquer literal acentuado comparado com `entrada_norm` — os dicionários `CATALOGO`/`PRECOS_REFERENCIA` estão a salvo porque a busca usa `norm(kw)`.

### WR-03: `srp_main.py` — texto "[A PESQUISAR]" em colunas numéricas quebra as fórmulas Δ% e o total SUMPRODUCT (#VALUE!)

**File:** `skills/licitacao-publica/scripts/srp_main.py:786-789,798-802,819-824`
**Issue:** Quando `vmerc` é `None`, as colunas I/J/K recebem a string `"[A PESQUISAR]"`. Consequências no Excel: (1) se o item ganhar mediana (L>0) sem `vmerc`, `=IF(L{row}>0,(L{row}/I{row})-1,"")` divide por texto → `#VALUE!`; (2) `V.UNIT.TR = IF(L>0,L,J)` devolve o texto quando não há mediana, e o total `=SUMPRODUCT(E...,N...)` com qualquer texto na faixa → `#VALUE!` na linha de total inteira. Basta 1 item sem preço de referência e sem mediana para invalidar o valor total estimado do processo.
**Fix:** Deixar as células I/J/K vazias (ou 0) e sinalizar "[A PESQUISAR]" apenas na coluna OBS; ou blindar as fórmulas: `=IF(AND(L{row}>0,ISNUMBER(I{row})),(L{row}/I{row})-1,"")` e `=SUMPRODUCT(E:E,IFERROR(N:N*1,0))`-equivalente por linha auxiliar.

### WR-04: `srp_main.py` — fallback de `buscar_id_item` pode associar a pesquisa de preços ao item errado

**File:** `skills/licitacao-publica/scripts/srp_main.py:864-874`
**Issue:** Se o match por descrição normalizada truncada em 40 chars falhar, a função retorna `content[-1]` ("o mais recente") de um `GET ...?page=0&size=100` **sem `sort`** — a ordem da página não é garantida pela API. O CATMAT, as fontes e a mediana passam a ser aplicados a um `idItemCotacao` arbitrário da cotação, violando silenciosamente a regra central "pesquisa por item". Duas descrições que coincidam nos primeiros 40 chars normalizados também colidem no match principal.
**Fix:** Usar o `idItemCotacao` retornado pelo próprio `POST` de criação (como faz `srp_por_item.processar_item`, que lê `items[0].get('idItemCotacao')` da resposta) em vez de re-buscar por descrição; se mantiver o fallback, logar WARN e pular o item em vez de adivinhar.

### WR-05: `fase1_carpintaria_precos.py` — `TypeError` quando a API retorna mediana sem `coeficienteVariacao`

**File:** `skills/licitacao-publica/scripts/fase1_carpintaria_precos.py:191`
**Issue:** `med_str = f"R${mediana:.2f} CV={cv:.0f}%" if mediana else "—"` guarda `mediana`, mas não `cv`. `get_mediana` retorna `d.get("coeficienteVariacao")` → `None` quando o campo falta; `f'{None:.0f}'` lança `TypeError` (reproduzido) dentro do worker do `ThreadPoolExecutor`, e `fut.result()` propaga o crash abortando o `main()` no meio do lote.
**Fix:**
```python
cv_str = f" CV={cv:.0f}%" if cv is not None else ""
med_str = f"R${mediana:.2f}{cv_str}" if mediana else "—"
```

### WR-06: `fase1_carpintaria_precos.py` — token Bearer colado direto no código-fonte versionado

**File:** `skills/licitacao-publica/scripts/fase1_carpintaria_precos.py:34`
**Issue:** `TOKEN = ""   # <<< COLAR BEARER TOKEN AQUI` instrui o usuário a editar um arquivo rastreado pelo git com uma credencial viva. Mesmo com expiração de ~10 min, um `git add -A` no intervalo grava o token no histórico (e tokens gov.br podem carregar claims pessoais no payload). Os outros dois scripts do mesmo fluxo já usam CLI (`srp_main --token`, `srp_por_item TOKEN` posicional) — este é o único que exige editar o fonte.
**Fix:**
```python
TOKEN = os.environ.get("SERPRO_TOKEN", "") or (sys.argv[1] if len(sys.argv) > 1 else "")
```

### WR-07: `srp_por_item.py` — `except:` nu em `load_state` reseta silenciosamente o estado e re-insere itens duplicados na cotação

**File:** `skills/licitacao-publica/scripts/srp_por_item.py:210-215`
**Issue:** Qualquer erro ao ler o arquivo de estado (JSON corrompido, permissão, encoding) — não apenas `FileNotFoundError` — cai no `except:` nu e devolve `{"itens": {}}`. O script então re-executa o PASSO 1 (`POST /v1/itens-cotacao/...`) para os 172 itens, **duplicando itens na cotação oficial** sem nenhum aviso. O `except:` nu também engole `KeyboardInterrupt`. (Distinto do known issue do caminho hardcoded: aqui o problema é o reset silencioso em corrupção, não o caminho.)
**Fix:**
```python
def load_state():
    try:
        with open(STATE, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"itens": {}}
    except json.JSONDecodeError as e:
        sys.exit(f"Estado corrompido em {STATE}: {e} — corrija ou remova manualmente.")
```

## Info

### IN-01: Imports mortos deixados pela migração

**File:** `skills/licitacao-publica/scripts/srp_main.py:16`; `skills/licitacao-publica/scripts/srp_por_item.py:8-9`; `skills/licitacao-publica/scripts/fase1_carpintaria_precos.py:26`
**Issue:** Verificado por grep: `base64` em `srp_main.py` ficou sem uso após a migração de `decode_jwt` para `pa` (commit 92378af); `statistics` e `math` em `srp_por_item.py` ficaram mortos após acbb288 (e `ThreadPoolExecutor`/`as_completed` já eram mortos — o comentário na linha 400 promete threading que não existe); `time` em `fase1` ficou morto após a remoção de `check_token` (cadcdaf).
**Fix:** Remover os imports não usados em cada arquivo.

### IN-02: `_parse_preco_br` — formatos ambíguos não cobertos pela suíte

**File:** `skills/licitacao-publica/scripts/precos_abertos.py:76-86`; `tests/test_precos_abertos.py:155-170`
**Issue:** Verificado em runtime: `"1,234.56"` (formato US, possível em JSON-LD de lojas internacionais) → `1.23456` (esperado 1234.56); `"1.049"` (milhar BR sem centavos, capturável pelo regex de blob `"price": ...` de `srp_main`) → `1.049` em vez de 1049. O parametrize cobre `"1.234.56"` mas não estas duas formas. Nos fluxos atuais o dano é mitigado pelo filtro `1 < v < 1_000_000` e por `min(conf)` — mas `min()` justamente prefere o valor mal-parseado (menor), podendo rebaixar o preço-alvo.
**Fix:** Adicionar os dois casos ao parametrize como caracterização; se quiser corrigir, tratar `"." presente sem ","` com heurística de 3 dígitos após o ponto (`1.049` → milhar).

### IN-03: `estatisticas` — chave `mediana_bruta` na verdade é a mediana pós-remoção de outliers

**File:** `skills/licitacao-publica/scripts/precos_abertos.py:113-119`
**Issue:** A variável `bruta` (linha 113) é a mediana bruta usada para a banda, mas o dict retorna `"mediana_bruta": round(statistics.median(validos), 4)` — mediana dos válidos. Consumidores (`pesquisar_abertos` linha 1083 de srp_main, prints) exibem "mediana bruta" que não é bruta. Comportamento consistente e testado, mas o nome induz a erro em relatório de conformidade.
**Fix:** Renomear a chave para `mediana` (ou expor ambas: `mediana_bruta` = `bruta`, `mediana` = dos válidos) num commit próprio, ajustando os consumidores.

### IN-04: `simplificar_similares` — docstring diz "entre vizinhos ordenados", implementação compara com a âncora do grupo

**File:** `skills/licitacao-publica/scripts/precos_abertos.py:160-183`
**Issue:** `perto` compara `i["alvo"]` sempre contra `grupo[0]["alvo"]` (primeiro do grupo), não contra o vizinho anterior. Com tol 15% e alvos 100/110/121: vizinhos estão a ≤10% entre si, mas 121 vs 100 = 21% fecha o grupo. O comportamento anti-encadeamento é provavelmente o desejado (mais conservador), mas contradiz a docstring.
**Fix:** Ajustar a docstring para "≤ tol_pct em relação ao primeiro alvo do grupo (evita encadeamento)".

### IN-05: `srp_por_item.py` — docstring de uso anuncia `[--lote N]`, mas o parse é posicional e `LOTE` nunca é usado

**File:** `skills/licitacao-publica/scripts/srp_por_item.py:5,18`
**Issue:** `LOTE = int(sys.argv[3])` — invocar como documentado (`python3 srp_por_item.py TOKEN EXP --lote 100`) crasha com `ValueError: invalid literal for int() with base 10: '--lote'`. Além disso `LOTE` não é referenciado em lugar nenhum (o corte real é por expiração do token, linha 403).
**Fix:** Remover `LOTE` e a menção `[--lote N]` da docstring (ou implementá-lo de fato limitando `pendentes[:LOTE]`).

### IN-06: Suíte — `import srp_main` mata a coleta do pytest com `sys.exit(1)` se `openpyxl` faltar; conftest expõe `srp_por_item` a import acidental

**File:** `tests/test_srp_main_consolidacao.py:11`; `tests/conftest.py:12-15`; `skills/licitacao-publica/scripts/srp_main.py:24-29`
**Issue:** (confiabilidade da suíte) `srp_main` executa `print(...); sys.exit(1)` no import quando `openpyxl` não está instalado — em vez de um erro de coleta legível, o pytest morre com saída opaca (reproduzido fora do venv). E o `sys.path` do conftest torna `srp_por_item` importável por nome; como esse módulo executa o fluxo de rede em nível de módulo (known issue), um futuro `import srp_por_item` em teste dispararia chamadas reais à API SERPRO durante a coleta.
**Fix:** No teste, `pytest.importorskip("openpyxl")` antes do `from srp_main import ...`; a médio prazo, mover o corpo executável de `srp_por_item.py` para `if __name__ == "__main__":` (já rastreado no known issue).

---

_Reviewed: 2026-07-07T02:59:44Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
