# Phase 1: Fundação — lib de fontes de preço + testes - Research

**Researched:** 2026-07-06
**Domain:** Refatoração interna Python (extração de lib compartilhada) + pytest, sem introdução de framework
**Confidence:** HIGH

## Summary

Esta fase é essencialmente uma auditoria de código + refatoração cirúrgica, não uma pesquisa de tecnologia nova. O achado central (via leitura direta dos 4 arquivos) é que a duplicação NÃO é cópia-e-cola idêntica: são **3 algoritmos de seleção de fontes/mediana diferentes e já divergentes** (`srp_main.py::selecionar_fontes` usa IQR/banda 0.5×–3.0×; `srp_por_item.py::selecionar_fontes_para_item` usa banda 0.30×–3.0× com prioridade a fonte governamental; `fase1_carpintaria_precos.py` não seleciona localmente, delega à mediana automática do SERPRO) mais **uma implementação canônica correta e documentada** em `precos_abertos.py::compor_mediana` (banda ao alvo + busca combinatória, é a que `docs/pncp_pesquisa_metodologia.md` descreve como algoritmo correto). `srp_main.py` já importa `precos_abertos` como módulo (`import precos_abertos as pa`) para o caminho `--abertos` — ou seja, para ESSA fatia a "lib compartilhada" já existe e já funciona; o real trabalho de LIB-01 é (a) formalizar essa dependência como uma interface reutilizável explícita, e (b) fazer as duas SERPRO-scripts (`srp_por_item.py`, `fase1_carpintaria_precos.py`) e o caminho SERPRO de `srp_main.py` pararem de reimplementar a seleção de fontes e passarem a chamar as mesmas funções de estatística/composição.

As funções que precisam de teste pytest (LIB-03: mediana composta, parsing BR, consolidação CATMAT) são **puras** — recebem listas/dicts, não fazem I/O de rede. Isso significa que o pytest não precisa de mocking de HTTP: os `_selftest()`/`--selftest` já embutidos em `precos_abertos.py` e `srp_main.py` são o esqueleto ideal para migrar para pytest (extrair os `assert` existentes, formalizar como `test_*` funções, adicionar os casos de borda que `CONCERNS.md` já lista como não cobertos).

Para empacotamento: `build.sh` zipa cada `skills/<nome>/` isoladamente a partir de `cd skills`, então qualquer lib nova deve viver **dentro de** `skills/licitacao-publica/scripts/` (mesmo padrão de import já usado: `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))`) para continuar distribuível via `.skill` sem exigir `pip install` do pacote em si. Os testes pytest, por outro lado, devem viver em `tests/` na raiz do repo (fora de `skills/`) para não inflar o `.skill` distribuído.

**Primary recommendation:** Não criar uma nova estrutura de pacote — elevar `precos_abertos.py` (já importado por `srp_main.py`) ao papel formal de módulo de estatística/composição compartilhado, mover a função `_parse_preco_br()` de `srp_main.py` para ele (ela é genérica, não específica de link), fazer `srp_por_item.py` e `fase1_carpintaria_precos.py` importá-lo da mesma forma que `srp_main.py` já faz, e escrever `tests/test_precos_abertos.py` na raiz do repo cobrindo os casos já existentes em `_selftest()` mais os gaps documentados em `CONCERNS.md`.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Parsing de preço BR (`_parse_preco_br`) | Shared Lib (estatística pura) | — | Função pura, sem I/O; hoje presa em `srp_main.py`, precisa ser importável por qualquer script |
| Estatística/outlier removal (`estatisticas`) | Shared Lib (estatística pura) | — | Já em `precos_abertos.py`; canônica, só precisa ser consumida por mais scripts |
| Composição de mediana ao alvo (`compor_mediana`) | Shared Lib (estatística pura) | — | Já em `precos_abertos.py`; é o algoritmo documentado em `docs/pncp_pesquisa_metodologia.md` como correto — deve substituir as 2 variantes divergentes em `srp_main.py`/`srp_por_item.py` |
| Simplificação/unificação de itens similares (`simplificar_similares`) | Shared Lib (estatística pura) | — | Já em `precos_abertos.py`, só usado por `srp_main.py --abertos` hoje |
| Consolidação por CATMAT+modelo (dedupe de pedido) | Shared Lib (parsing/regra de negócio) | CLI Script | Hoje só existe em `srp_main.py::processar_pedido` — não duplicada nos outros 3, mas precisa de teste (LIB-03) |
| Cliente HTTP Dados Abertos (`_get`/`coletar_precos`) | HTTP/API Client | Shared Lib | stdlib `urllib`; já isolado em `precos_abertos.py`, não precisa mudar |
| Cliente HTTP SERPRO (token Bearer) | HTTP/API Client | — | 3 implementações divergentes (urllib em `srp_main.py`; `requests` em `srp_por_item.py` e `fase1_carpintaria_precos.py`) — não precisa unificar backend HTTP nesta fase, mas deve delegar seleção/mediana à Shared Lib |
| JWT decode/expiry check | HTTP/API Client (auxiliar) | — | Duplicado 2× (`srp_main.py::decode_jwt/token_valido`, `fase1_carpintaria_precos.py::check_token`) — baixo risco, candidato a unificação mas fora do escopo mínimo de LIB-01/03/04 |
| Orquestração CLI (argparse, main) | CLI Script | — | Permanece em cada script — não deve ir para a lib |
| Testes pytest | Test Suite | — | Novo — vive em `tests/` na raiz, fora de `skills/` |
| Empacotamento `.skill` | Skill Distribution | — | `build.sh` zipa só `skills/*/`; lib deve ficar dentro de `skills/licitacao-publica/scripts/` |
| Skill global obsoleta (`~/.claude/skills/licitacao-publica-v2`) | Environment/OS (fora do repo) | — | Remoção é uma operação de filesystem no ambiente do usuário, não uma mudança de código |

## Project Constraints (from CLAUDE.md)

- **Trabalho em pt-BR**: comentários, docstrings, nomes de variáveis de negócio e mensagens ao usuário em português. Nomes de campo técnico de API (ex.: `precoUnitario`, `idItemCotacao`) permanecem no idioma original da API.
- **stdlib-first**: `srp_main.py` e `precos_abertos.py` se declaram explicitamente "sem dependências externas (stdlib)" nos seus próprios docstrings — a lib extraída **não pode** introduzir uma dependência de terceiros para servir esses dois scripts. `requests` é uma dependência já aprovada (está em `pip install openpyxl unidecode requests` no CLAUDE.md) mas só para os scripts que já a usam (`srp_por_item.py`, `fase1_carpintaria_precos.py`).
- **Nunca deletar fonte de preço** — só desabilitar via `PUT .../itens-cotacao-fonte/{id}` com body `false`. Regra de domínio que qualquer função de seleção de fontes na lib deve respeitar (é um `PUT`, não `DELETE`).
- **Pesquisa de preço é por item, nunca por bloco; CATMAT genérico é proibido.** Não altera o desenho da lib desta fase, mas qualquer teste de consolidação por CATMAT deve validar que itens com specs diferentes não colapsam.
- **UASG 744030 / CMASM**: não relevante para esta fase (sem geração de documento).
- Scripts executáveis diretamente (`python skills/licitacao-publica/scripts/X.py`), sem instalação via pip do próprio projeto — a lib extraída deve manter essa invocação funcionando sem alterações de comando.
- `./build.sh` empacota cada skill isoladamente a partir de `skills/*/` — qualquer novo módulo compartilhado deve estar dentro de `skills/licitacao-publica/scripts/` para ser incluído no `.skill` de licitacao-publica.
- Sem suíte de testes e sem linter hoje — este é o primeiro pytest do repositório; não há convenção prévia a seguir, então a decisão de layout é desta fase.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| LIB-01 | Fontes de preço consumidas via lib Python compartilhada com interface comum (consulta → preços normalizados + metadados de origem), migrando as 4 implementações duplicadas | Ver inventário file:line abaixo (`## Duplication Inventory`) e `## Architecture Patterns` — a "interface comum" já existe parcialmente em `precos_abertos.py`; falta (a) mover `_parse_preco_br` para lá, (b) fazer `srp_por_item.py`/`fase1_carpintaria_precos.py` consumirem `estatisticas()`/`compor_mediana()` em vez de reimplementar seleção de fontes, (c) alinhar `srp_main.py::selecionar_fontes` (caminho SERPRO) ao mesmo algoritmo |
| LIB-03 | Estatística de mediana composta, parsing de preço BR e consolidação CATMAT cobertas por testes pytest | Ver `## Validation Architecture` — funções são puras, sem I/O; `_selftest()` existentes são o esqueleto de partida; gaps listados em CONCERNS.md (all-outliers, single price, division-by-zero em `simplificar_similares`, dot-as-thousands price format) |
| LIB-04 | Skill global obsoleta `~/.claude/skills/licitacao-publica-v2` removida | Confirmado presente no ambiente (`~/.claude/skills/licitacao-publica-v2/`), clone quase idêntico do `skills/licitacao-publica/` do repo (mesmo `name:` no frontmatter, mesmas referências, sem `scripts/`) — remoção é `rm -rf` fora do repo, tarefa de ambiente/OS, não de código |

</phase_requirements>

## Duplication Inventory (file:line)

> Achado central: a duplicação é de **responsabilidade conceitual** (seleção de fonte + composição de mediana), não de código copiado literalmente. Os 3 caminhos SERPRO já divergiram em comportamento.

### 1. HTTP request wrapper (por fonte)

| Arquivo | Função | Linhas | Backend | Base API |
|---------|--------|--------|---------|----------|
| `srp_main.py` | `req()` | 178–214 | `urllib` (stdlib) | SERPRO (token) |
| `precos_abertos.py` | `_get()` | 32–43 | `urllib` (stdlib) | Dados Abertos (sem token) |
| `srp_por_item.py` | `api_get/api_post/api_put()` | 218–228 | `requests` | SERPRO (token) |
| `fase1_carpintaria_precos.py` | `session.get/post/put` inline (`sess()`) | 133–136, chamadas em 148–186 | `requests.Session` | SERPRO (token) |

**Não unificar o backend HTTP nesta fase** — `srp_main.py`/`precos_abertos.py` são stdlib-only por design declarado; `srp_por_item.py`/`fase1_carpintaria_precos.py` usam `requests` (já aprovado) e ganham `ThreadPoolExecutor`+`Session` para paralelismo. Unificar exigiria abrir mão de um dos dois design goals sem necessidade — a duplicação real e de baixo risco de correção está nas camadas abaixo.

### 2. JWT decode / expiração de token

| Arquivo | Função | Linhas | Observação |
|---------|--------|--------|------------|
| `srp_main.py` | `decode_jwt()`, `token_valido()` | 163–176 | `base64.b64decode`, sem verificação de assinatura |
| `fase1_carpintaria_precos.py` | `check_token()` | 138–146 | `base64.urlsafe_b64decode`, mesma lógica, nome/variante diferente |
| `srp_por_item.py` | `trem()` | 22 | Não decodifica — recebe `EXP` já decodificado via `sys.argv[2]` |

Duplicação real (2×), risco baixo, candidato natural a uma função `decode_jwt_exp(token)` na lib — mas **não é exigido** por LIB-01/03/04 explicitamente (não está nos 4 arquivos-alvo listados no critério de sucesso 1... na verdade `srp_main.py` e `fase1_carpintaria_precos.py` estão entre os 4, então migrar esta função também satisfaz LIB-01 com custo mínimo). Recomendação: incluir no escopo por ser trivial e sem risco de regressão (não afeta mediana).

### 3. Seleção de fontes + composição de mediana (SERPRO, caminho com token) — **3 algoritmos divergentes**

| Arquivo | Função | Linhas | Algoritmo |
|---------|--------|--------|-----------|
| `srp_main.py` | `selecionar_fontes()` + `aplicar_selecao()` + `obter_consolidacao()` | 928–998 | Banda 0.5×–3.0× vs. `vmerc`; sem `vmerc`, usa IQR; seleciona até 3 mais próximas da mediana dos válidos. **Não garante ≥1 fonte governamental.** |
| `srp_por_item.py` | `selecionar_fontes_para_item()` | 231–309 | Banda 0.30×–3.0× vs. preço-alvo (`v_mercado×(1+overhead)`); prioriza 1 fonte `SISRP/SISPP/SRP`; relaxa para 0.15×–5.0× se nada sobrar. **Este é o algoritmo documentado em `docs/pncp_pesquisa_metodologia.md` como correto.** |
| `fase1_carpintaria_precos.py` | `buscar_precos()` + `get_mediana()` | 169–186 | Não seleciona localmente — dispara a busca e lê a `mediana`/`coeficienteVariacao` que o próprio SERPRO já calculou. Nenhuma lógica de outlier local. |
| `precos_abertos.py` (referência, caminho sem token) | `compor_mediana()` | 93–125 | Banda ao alvo (`margem_outlier=3.0`), busca combinatória de trios/pares minimizando `(ge, dist, -k, spread)` — a mais rigorosa e a única com `_selftest()`. |

**Implicação para o planner:** a migração para "interface comum" (LIB-01) precisa decidir qual algoritmo é a fonte da verdade. `docs/pncp_pesquisa_metodologia.md` (regra de domínio já documentada, não uma escolha desta fase) aponta para o algoritmo de `srp_por_item.py` (banda 0.30–3.0 + governamental obrigatória) no caminho SERPRO, e `precos_abertos.compor_mediana` no caminho Dados Abertos. `srp_main.py::selecionar_fontes()` é o que mais diverge da regra documentada (banda 0.5–3.0, sem exigência de fonte governamental) — é candidato a correção de comportamento, não só de local do código.
**Risco:** corrigir o algoritmo de `srp_main.py` é uma mudança de COMPORTAMENTO, não apenas de organização de código — o critério de sucesso 4 desta fase só exige regressão-zero para `srp_main.py --abertos` e `precos_abertos.py` (caminho sem token). O caminho SERPRO com token não tem esse mesmo requisito de paridade — dá margem para alinhar ao algoritmo correto sem violar "mesma pesquisa de preço de antes".

### 4. Criação de item na cotação (POST) — 3 variações de payload

| Arquivo | Função | Linhas | Payload |
|---------|--------|--------|---------|
| `srp_main.py` | `criar_item_pncp()` | 868–883 | Inclui `codigo` (CATMAT) já na criação; `quantidade: 1` fixo (regra de domínio) |
| `srp_por_item.py` | inline em `processar_item()` PASSO 1 | 324–337 | Sem `codigo`; CATMAT aplicado depois via PASSO 2 |
| `fase1_carpintaria_precos.py` | `criar_item()` | 148–159 | Sem `codigo`; CATMAT aplicado depois via `aplicar_catmat()` |

### 5. Aplicar CATMAT ao item (PUT) — **endpoints inconsistentes, possível bug pré-existente**

| Arquivo | Linhas | Endpoint usado |
|---------|--------|----------------|
| `srp_main.py::pesquisar_precos_item` | 900 | `PUT /v1/itens-cotacao/{id}/{catmat}/M` |
| `fase1_carpintaria_precos.py::aplicar_catmat` | 161–167 | `PUT /v1/itens-cotacao/{iid}/{catmat}/M` (mesmo padrão) |
| `srp_por_item.py::processar_item` PASSO 2 | 340–347 | `GET` corpo completo, seta `body['codigoCatmat']`, `PUT /v1/itens-cotacao/{iid}` (**endpoint diferente**, sem `/{catmat}/M` no path) |

Flagar como Open Question — não é escopo desta fase corrigir (exigiria token SERPRO ativo para testar qual dos dois realmente funciona), mas o inventário deve registrar a inconsistência para quem migrar essas 3 chamadas para uma função comum `aplicar_catmat(session_ou_req, iid, catmat)`.

### 6. Parsing de preço BR — não duplicado 4×, só existe em 1 lugar

| Arquivo | Função | Linhas |
|---------|--------|--------|
| `srp_main.py` | `_parse_preco_br()` | 243–253 |

Usado internamente por `_precos_jsonld()`, `_precos_de_html()`, `extrair_preco_link()` (extração de preço de link de mercado, não de API governamental). Não duplicado em `precos_abertos.py`, `srp_por_item.py`, `fase1_carpintaria_precos.py` — esses consomem `precoUnitario` já numérico da API. **Ainda assim, é genérico e deve ir para a lib** (LIB-03 pede teste explícito de "parsing de preço BR").

### 7. Consolidação por CATMAT (dedupe de itens do pedido) — só existe em 1 lugar

| Arquivo | Função | Linhas |
|---------|--------|--------|
| `srp_main.py` | `processar_pedido()` (bloco de consolidação) | 643–660 |

Não duplicado nos outros 3 scripts (eles usam tabelas `ITENS` pré-populadas, não fazem dedupe dinâmico). LIB-03 exige teste desta lógica mesmo sem duplicação, porque `CONCERNS.md` já documenta um caso de bug real: itens sem modelo detectável colapsam incorretamente (ex.: "câmera" com typo vs. "camera" sem, mesma CATMAT genérica, merge indevido).

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python stdlib (`statistics`, `itertools`, `re`, `unicodedata`) | 3.x (repo roda em 3.14.4 local) | Estatística, parsing, normalização | Já em uso; zero dependência nova para a lib de estatística |
| `pytest` | 9.1.1 (verificado via `pip index versions`) [ASSUMED — recomendação vem de conhecimento geral, não de doc oficial consultada nesta sessão; existência/versão confirmada no registro] | Test runner | Padrão de fato do ecossistema Python; nenhuma alternativa (`unittest` puro, `nose2`) oferece a mesma ergonomia de fixtures/parametrize para os casos de borda exigidos |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `unittest.mock` (stdlib) | 3.x | Mockar `urllib.request.urlopen` / `requests.get` se algum teste precisar simular resposta de API | **Não necessário para LIB-03** — as funções exigidas (`compor_mediana`, `estatisticas`, `_parse_preco_br`, consolidação CATMAT) são puras; só citar aqui para não normatizar `responses`/`requests-mock`/`httpretty` como dependência nova |
| `openpyxl` | 3.1.5 [VERIFIED: já em uso no codebase — grep confirma import ativo em `srp_main.py`] | Geração de planilha | Não afetado por esta fase, citado só para escopo negativo (esta fase não toca `gerar_planilha()`) |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| pytest | `unittest` (stdlib puro) | Zero dependência nova, mas sem `parametrize`/fixtures ergonômicas para os ~20-30 casos de borda que `CONCERNS.md` pede; repo já tem `requests` como precedente de dependência de teste aprovada, então adicionar `pytest` como dev-dependency é consistente |
| Um único módulo de lib compartilhado entre `licitacao-publica` e `analise-arp` | Manter a lib só dentro de `skills/licitacao-publica/scripts/` | `analise-arp` não consome fontes de preço (é execução pós-homologação, domínio diferente) — não há necessidade de lib cross-skill nesta fase; um `lib/` top-level exigiria mudar `build.sh` e quebraria a distribuição `.skill` standalone |

**Installation:**
```bash
python3 -m venv .venv          # ambiente atual é "externally-managed" (PEP 668) — pip install direto falha
source .venv/bin/activate
pip install pytest openpyxl unidecode requests
```

**Version verification:** `pip index versions pytest` → `9.1.1` (mais recente); `pip index versions openpyxl` → `3.1.5`. Ambos confirmados ao vivo nesta sessão via registro PyPI.

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| pytest | PyPI | Projeto pytest-dev, ubíquo (>15 anos) [ASSUMED — conhecimento geral, não confirmado por doc oficial nesta sessão] | Sinal de downloads indisponível na ferramenta local (`weeklyDownloads: null`) | github.com/pytest-dev/pytest | SUS (motivo real: `too-new` é artefato de `publishedAt` = data do ÚLTIMO release, não da idade do projeto; `unknown-downloads` é limitação da fonte de dados local, não sinal de risco) | Aprovado com nota — projeto amplamente conhecido; planner deve inserir `checkpoint:human-verify` antes do `pip install pytest` por rigor de processo, mas o risco real é baixo |
| openpyxl | PyPI | Já em uso ativo no codebase hoje (import confirmado em `srp_main.py`) | Indisponível na ferramenta local | foss.heptapod.net/openpyxl/openpyxl | SUS (mesma limitação de `unknown-downloads`) | Aprovado — dependência pré-existente, não uma introdução desta fase |
| requests | PyPI | Já em uso ativo (`srp_por_item.py`, `fase1_carpintaria_precos.py`) e listado em CLAUDE.md | Indisponível na ferramenta local | github.com/psf/requests | SUS (mesma limitação) | Aprovado — dependência pré-existente |
| unidecode | PyPI | Listado como dependência em CLAUDE.md/docs, mas **não importado em nenhum arquivo do repo** (grep confirma zero `import unidecode`; `norm()` usa `unicodedata` stdlib) | Indisponível na ferramenta local | Nenhum repo listado pelo checker | SUS (`no-repository`, `unknown-downloads`) | **Não instalar / não recomendar** — dependência fantasma documentada mas não usada; não faz parte do escopo de código desta fase, mas vale nota em Open Questions para o planner não a arrastar sem necessidade |

**Packages removed due to [SLOP] verdict:** nenhum.
**Packages flagged as suspicious [SUS]:** todos os 4 acima receberam `SUS` pela ferramenta local, mas pelo motivo sistêmico `unknown-downloads` (a fonte de dados de download não está configurada neste ambiente) — não há sinal real de pacote malicioso/hallucinado em nenhum. `pytest` é o único pacote genuinamente NOVO introduzido por esta fase; os outros 3 já são dependências pré-existentes e ativamente usadas (exceto `unidecode`, que é uma dependência documentada mas morta).

*`pytest` foi recomendado a partir de conhecimento geral (treinamento), não de doc oficial consultada nesta sessão — está tag `[ASSUMED]` conforme protocolo de proveniência. O planner deve tratar o `pip install pytest` como um passo atrás de `checkpoint:human-verify` por rigor, mas a familiaridade do pacote (padrão de fato do ecossistema Python) reduz o risco prático a quase zero.*

## Architecture Patterns

### System Architecture Diagram

```text
┌─────────────────────────────────────────────────────────────┐
│  CLI Scripts (permanecem finos, orquestração apenas)        │
│  srp_main.py │ precos_abertos.py │ srp_por_item.py │        │
│  fase1_carpintaria_precos.py                                 │
└───────┬──────────────┬───────────────┬───────────────┬──────┘
        │              │               │               │
        │ import       │ import        │ import        │ import
        ▼              ▼               ▼               ▼
┌─────────────────────────────────────────────────────────────┐
│         SHARED LIB (dentro de scripts/, sem pip install)     │
│  precos_abertos.py (papel elevado a módulo de estatística)   │
│  ├─ _parse_preco_br()      ← MOVIDO de srp_main.py           │
│  ├─ estatisticas()         ← já existe, canônica             │
│  ├─ compor_mediana()       ← já existe, canônica             │
│  ├─ simplificar_similares()← já existe                       │
│  └─ decode_jwt_exp()       ← NOVO, unifica srp_main+fase1     │
└───────┬───────────────────────────────────────────────────────┘
        │ consumida por cada cliente HTTP (não migrado nesta fase)
        ▼
┌──────────────────┐  ┌──────────────────┐
│ Dados Abertos     │  │ SERPRO (token)    │
│ urllib (stdlib)   │  │ urllib OU requests│
│ coletar_precos()  │  │ (3 clientes hoje) │
└──────────────────┘  └──────────────────┘
        │                       │
        ▼                       ▼
┌─────────────────────────────────────────────────────────────┐
│         TESTES pytest (fora de skills/, raiz do repo)        │
│  tests/test_precos_abertos.py                                 │
│  ├─ casos migrados de _selftest() existentes                  │
│  └─ casos novos: all-outliers, single-price, div-by-zero,      │
│     preço "1.234.56" (ponto como milhar sem vírgula decimal)   │
└─────────────────────────────────────────────────────────────┘
```

### Recommended Project Structure

```
skills/licitacao-publica/scripts/
├── srp_main.py              # CLI — importa precos_abertos (já faz isso hoje)
├── precos_abertos.py        # LIB — estatística/composição/parsing (papel elevado nesta fase)
├── srp_por_item.py          # CLI — passa a importar precos_abertos p/ seleção/mediana
├── fase1_carpintaria_precos.py  # CLI — idem
└── (sem novo diretório — evita mexer em build.sh)

tests/                        # NOVO — raiz do repo, fora de skills/ (não entra no .skill)
├── conftest.py               # sys.path.insert(skills/licitacao-publica/scripts) — mesmo padrão do próprio código
├── test_precos_abertos.py    # estatisticas(), compor_mediana(), simplificar_similares(), _parse_preco_br()
└── test_srp_main_consolidacao.py  # consolidação por CATMAT+modelo (processar_pedido)
```

### Pattern 1: Elevar módulo-script a "lib importável" sem reestruturar pacote

**What:** Em vez de criar um pacote novo (`lib/`, `core/`, `__init__.py`), tratar `precos_abertos.py` como o módulo de estatística compartilhado — ele já é importado com sucesso por `srp_main.py` via `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))` + `import precos_abertos as pa`.
**When to use:** Quando os scripts já vivem no mesmo diretório e o import relativo via `sys.path` já está testado em produção (é o caso aqui).
**Example:**
```python
# Fonte: skills/licitacao-publica/scripts/srp_main.py, linhas 20-22 (padrão já em produção)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa
...
comp = pa.compor_mediana(fontes, alvo) if alvo else None
```
Replicar esse padrão em `srp_por_item.py` e `fase1_carpintaria_precos.py` para consumir `pa.estatisticas()`/`pa.compor_mediana()` em vez de suas seleções locais.

### Pattern 2: Testes de função pura sem mock de rede

**What:** As funções exigidas por LIB-03 recebem listas de dicts já resolvidas (`[{"precoUnitario": 12.0}, ...]`) — não fazem request HTTP internamente.
**When to use:** Sempre que o teste alvo for `estatisticas()`, `compor_mediana()`, `simplificar_similares()`, `_parse_preco_br()` — não precisa de `unittest.mock`, `responses`, nem servidor fake.
**Example:**
```python
# Fonte: skills/licitacao-publica/scripts/precos_abertos.py, linhas 193-223 (_selftest existente — usar como seed)
def test_compor_mediana_escolhe_trio_no_alvo():
    fontes = [{"precoUnitario": v} for v in [5, 8, 10, 11, 12, 40]]
    c = compor_mediana(fontes, alvo=11)
    assert c["mediana"] == 11
    assert c["selecionados"] == [10, 11, 12]
    assert c["delta_alvo_pct"] == 0.0
```

### Anti-Patterns to Avoid

- **Criar um pacote pip-instalável (`setup.py`/`pyproject.toml`) para a lib:** quebra a invocação direta documentada em CLAUDE.md (`python skills/licitacao-publica/scripts/srp_main.py ...`) e exige `pip install -e .`, que o usuário não faz hoje. Ficar no padrão `sys.path.insert` já testado.
- **Mover a lib para fora de `skills/licitacao-publica/`:** `build.sh` só empacota `skills/*/` — um diretório-lib no root do repo não entraria no `.skill` distribuído, quebrando quem instala o skill isoladamente (fora deste repo).
- **"Consertar" os 3 algoritmos de seleção de fontes SERPRO para ficarem idênticos ao de `precos_abertos.compor_mediana` sem testar contra o comportamento real da API SERPRO:** o critério de sucesso 4 desta fase só exige paridade para o caminho Dados Abertos. Alinhar o caminho SERPRO é desejável (resolve a divergência documentada no inventário acima) mas não tem teste automatizado possível sem token ativo — deve ser um `checkpoint:human-verify`, não uma asserção pytest.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|--------------|-----|
| Mock de resposta HTTP para testar parsing/estatística | `responses`/`requests-mock`/`httpretty` (dependência nova) | Nada — as funções exigidas por LIB-03 são puras, testáveis com literais Python | Adicionar uma lib de mocking quando a função nem faz I/O é over-engineering; viola o princípio stdlib-first do projeto |
| Runner de teste customizado (script com `assert` e `sys.exit`) | Continuar com `_selftest()`/`--selftest` ad-hoc | `pytest` | O padrão atual (`_selftest()`, `--selftest`) já prova que os casos existem — só falta formalizar como pytest para ganhar discovery automático, relatório de falha legível e CI-readiness |
| Framework de fixture/parametrização próprio | Um dict de casos + loop manual | `@pytest.mark.parametrize` | pytest já resolve isso nativamente; um loop manual perde a granularidade de "qual caso falhou" no relatório |

**Key insight:** Esta fase não precisa de nenhuma dependência de teste alem do próprio pytest. As funções-alvo já são puras; o trabalho é organizacional (extrair, importar, testar), não arquitetural.

## Common Pitfalls

### Pitfall 1: Assumir que "migrar para a lib" significa unificar comportamento das 3 seleções SERPRO

**What goes wrong:** Alterar `srp_main.py::selecionar_fontes()` para usar o algoritmo de `compor_mediana()` muda a mediana calculada para cotações SERPRO já em andamento — se aplicado sem cuidado, pode invalidar planilhas já entregues/homologadas.
**Why it happens:** O critério de sucesso 4 desta fase (regressão-zero) só cobre o caminho Dados Abertos (`--abertos` + `precos_abertos.py`), não o caminho SERPRO — é fácil interpretar "migrar as 4 implementações" como "devem ficar comportamentalmente idênticas".
**How to avoid:** Migrar a estrutura de código (imports, remoção de duplicação literal) sem necessariamente trocar o algoritmo do caminho SERPRO nesta fase; se o algoritmo for alinhado, documentar explicitamente que é uma correção de comportamento (não uma preservação) e colocar atrás de `checkpoint:human-verify`.
**Warning signs:** Testes pytest de `compor_mediana`/`estatisticas` passam, mas nenhum teste cobre `selecionar_fontes()` (caminho SERPRO) porque ele não é function pura e não tem `_selftest()` prévio — se o planner tentar testá-lo, vai precisar de fixtures inventadas, não característicos.

### Pitfall 2: Zero-division em `simplificar_similares()` já documentado, mas fácil de esquecer no teste

**What goes wrong:** `precos_abertos.py` linha 150: `(i["alvo"] - grupo[0]["alvo"]) / grupo[0]["alvo"] * 100` — se `grupo[0]["alvo"] == 0`, `ZeroDivisionError`.
**Why it happens:** `alvo` vem de `vmerc * (1 + margem_pct/100)` — um item processado sem `vmerc` (preço de mercado não identificado) e sem alerta anterior teoricamente não deveria chegar aqui (`compor_mediana` já filtra `if not alvo`), mas a guarda não existe na própria `simplificar_similares`.
**How to avoid:** Adicionar teste pytest explícito com `alvo=0` no primeiro item do grupo E uma guarda (`if grupo and grupo[0]["alvo"]:`) como parte da migração — LIB-03 pede cobertura de "casos existentes", e este é um caso conhecido e documentado em `CONCERNS.md`.
**Warning signs:** Nenhum — é silencioso até acontecer; só aparece com um `ZeroDivisionError` em produção.

### Pitfall 3: `unidecode` como dependência fantasma pode ser "corrigida" por engano

**What goes wrong:** CLAUDE.md e `docs/Instalar dependências.md` listam `unidecode` como dependência, mas nenhum arquivo do repo o importa — `norm()` usa `unicodedata.normalize("NFD", ...)` (stdlib) desde sempre. Um executor apressado pode "resolver" isso adicionando `import unidecode` a `precos_abertos.py` achando que está fechando um gap, introduzindo uma dependência nova sem necessidade.
**Why it happens:** A documentação está desatualizada (drift entre docs e código) — não é um requisito desta fase, mas está no caminho de quem for tocar nos arquivos de instalação.
**How to avoid:** Não adicionar `import unidecode` em lugar nenhum durante esta fase; se o planner quiser resolver a inconsistência documental, é atualizar CLAUDE.md/docs removendo `unidecode` da lista, não o contrário.
**Warning signs:** Um PR desta fase que adiciona `unidecode` ao `pip install` de teste ou a algum import é sinal de scope creep.

### Pitfall 4: Ambiente Python local é "externally-managed" (PEP 668)

**What goes wrong:** `pip install pytest` falha direto com `error: externally-managed-environment` neste ambiente (confirmado ao vivo nesta sessão).
**Why it happens:** Distribuições Linux recentes (Debian/Ubuntu-based) bloqueiam `pip install` fora de venv por padrão.
**How to avoid:** Criar `.venv` (`python3 -m venv .venv && source .venv/bin/activate`) antes de instalar `pytest`/`openpyxl`/`requests` para os testes — documentar isso explicitamente no plano, já que CLAUDE.md hoje assume `pip install X` funciona direto (funcionava em ambientes mais antigos, não neste).
**Warning signs:** Comando de instalação do plano falha no Wave 0 se não passar por venv primeiro.

## Code Examples

Padrões extraídos diretamente do código já existente no repo (não é doc externa — é o próprio codebase):

### Import de módulo-lib local (padrão já em produção)
```python
# Fonte: skills/licitacao-publica/scripts/srp_main.py, linhas 20-22
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import precos_abertos as pa
```

### Conversão de _selftest() ad-hoc para pytest
```python
# ANTES — skills/licitacao-publica/scripts/precos_abertos.py, linhas 193-223 (função monolítica com asserts)
def _selftest():
    e = estatisticas([{"precoUnitario": v} for v in [10, 11, 12, 12, 13, 1000, 0.01]])
    assert e["n_validos"] == 5 and e["mediana_bruta"] == 12, e
    ...

# DEPOIS — tests/test_precos_abertos.py (formato pytest, um caso por função)
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills/licitacao-publica/scripts"))
from precos_abertos import estatisticas, compor_mediana, simplificar_similares, _parse_preco_br

def test_estatisticas_remove_outliers():
    e = estatisticas([{"precoUnitario": v} for v in [10, 11, 12, 12, 13, 1000, 0.01]])
    assert e["n_validos"] == 5
    assert e["mediana_bruta"] == 12
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|---------------|--------|
| `_selftest()` chamado via flag `--selftest` (assert manual, sem discovery) | pytest com `test_*` discovery automático | Nesta fase | Ganha relatório de falha por caso, CI-readiness, e parametrização para os casos de borda que `CONCERNS.md` já lista |
| 3 algoritmos de seleção de fontes SERPRO coexistindo sem documentação da divergência | Inventário explícito (este documento) + decisão consciente de qual é canônico | Nesta fase (documentação); correção de comportamento é decisão do planner/execução | Reduz risco de que a "unificação" da lib mude silenciosamente qual mediana sai de cada script |

**Deprecated/outdated:**
- `docs/Instalar dependências.md` e `CLAUDE.md` listam `unidecode` como dependência — está morta no código atual (usa `unicodedata` stdlib). Não é escopo desta fase corrigir, mas registrado para não ser recriada por engano.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `pytest` é a escolha correta de test runner para este projeto | Standard Stack | Baixo — é o padrão de fato do ecossistema Python; alternativa (`unittest` puro) funcionaria mas com pior ergonomia. Confirmar com o usuário só se houver preferência explícita não capturada em CONTEXT.md |
| A2 | O algoritmo de `srp_por_item.py::selecionar_fontes_para_item` (banda 0.30–3.0 + governamental obrigatória) é o "correto" por estar documentado em `docs/pncp_pesquisa_metodologia.md` | Duplication Inventory, item 3 | Médio — se o usuário/oficial de licitação considerar `srp_main.py::selecionar_fontes` (banda 0.5–3.0) intencional para algum caso de uso não documentado, alinhar os dois pode ser uma correção indevida. Recomendo confirmar com o usuário antes de mudar comportamento do caminho SERPRO (não apenas mover código) |
| A3 | `unidecode` pode ser ignorado/removido da documentação sem impacto | Common Pitfalls #3 | Baixo — nenhum import ativo encontrado via grep no repo inteiro; risco de estar errado é a possibilidade de um script fora do que foi lido (ex.: ferramenta HTML) referenciá-lo, mas ferramentas HTML são JS, não Python, então não se aplica |

## Open Questions

1. **Qual dos 2 endpoints de "aplicar CATMAT" (`PUT /v1/itens-cotacao/{id}/{catmat}/M` vs. `PUT /v1/itens-cotacao/{iid}` com body) realmente funciona na API SERPRO atual?**
   - What we know: `srp_main.py` e `fase1_carpintaria_precos.py` usam o primeiro padrão; `srp_por_item.py` usa o segundo. Ambos foram escritos como scripts funcionais (não são código morto óbvio).
   - What's unclear: Sem token SERPRO ativo nesta sessão de pesquisa, não foi possível testar qual (ou se ambos) retornam 200.
   - Recommendation: Não bloquear esta fase por isso — registrar como findable-later; se a fase decidir unificar a chamada de "aplicar CATMAT" na lib, testar manualmente com token antes de remover qualquer um dos dois padrões (`checkpoint:human-verify`).

2. **O algoritmo de seleção de fontes de `srp_main.py` (caminho SERPRO) deve ser corrigido para bater com `docs/pncp_pesquisa_metodologia.md`, ou isso é uma fase separada?**
   - What we know: A divergência existe e está documentada no inventário acima.
   - What's unclear: Se corrigir está dentro do espírito de LIB-01 ("interface comum") ou é uma correção de bug que deveria ter seu próprio requirement/fase.
   - Recommendation: Sugiro ao planner tratar como parte de LIB-01 (é literalmente um dos 4 arquivos-alvo do critério de sucesso 1), mas exigir `checkpoint:human-verify` antes de considerar a correção "pronta", já que muda mediana calculada em cotações reais.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | Todos os scripts | ✓ | 3.14.4 | — |
| `pip` | Instalar pytest/openpyxl/requests | ✓ (mas bloqueado por PEP 668) | 26.1.2 | Criar `.venv` antes de qualquer `pip install` |
| `pytest` | LIB-03 (testes) | ✗ | — | Instalar em `.venv` — sem fallback viável, é bloqueante |
| `openpyxl` | Scripts existentes (não afetado por esta fase, mas necessário para rodar `srp_main.py` de ponta a ponta) | ✗ neste ambiente | — | Instalar em `.venv` |
| `requests` | `srp_por_item.py`, `fase1_carpintaria_precos.py` | ✓ | 2.32.5 | — |
| `unidecode` | Nenhum uso real no código (dependência fantasma) | ✗ | — | Não instalar — não é necessário |
| `venv` (módulo stdlib) | Isolar instalação de `pytest`/`openpyxl` | ✓ | — | — |

**Missing dependencies with no fallback:**
- `pytest` — bloqueante para LIB-03; deve ser instalado em `.venv` no Wave 0 do plano.

**Missing dependencies with fallback:**
- `openpyxl` — instalável no mesmo `.venv`; sem isso, `srp_main.py` falha ao importar (linha 24-29, já tem tratamento de erro `ImportError` com mensagem amigável), mas não bloqueia especificamente os testes pytest das funções-alvo (que não importam `openpyxl`).

## Validation Architecture

> `workflow.nyquist_validation` está explicitamente `false` em `.planning/config.json` — seção omitida conforme regra. A cobertura pytest ainda é obrigatória por LIB-03 (requisito de produto, não do harness de validação Nyquist); ver `## Common Pitfalls` e `## Code Examples` para os padrões de teste recomendados.

## Security Domain

`security_enforcement: true`, `security_asvs_level: 1` em `.planning/config.json`.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-------------------|
| V2 Authentication | Não diretamente | O Bearer token SERPRO é uma credencial de terceiro (Compras.gov.br), não autenticação da própria aplicação — fora do perímetro desta fase (é refatoração de lib, não de fluxo de auth) |
| V3 Session Management | Não | N/A — scripts CLI sem sessão persistente própria |
| V4 Access Control | Não | N/A |
| V5 Input Validation | Sim | `_parse_preco_br()` já rejeita strings não numéricas (`try/except ValueError`); teste pytest desta fase deve cobrir entradas malformadas (`"R$"`, string vazia, `None`) — já existe um caso (`_parse_preco_br("R$") is None`) no `--selftest` atual, migrar para pytest |
| V6 Cryptography | Parcial — já é um Concern conhecido, não desta fase | `decode_jwt()`/`check_token()` decodificam o JWT sem verificar assinatura (`CONCERNS.md` já documenta isso como CRITICAL/MEDIUM). Esta fase pode mover a função para a lib compartilhada, mas **não é escopo corrigir a falta de verificação de assinatura** — é uma decisão de produto (o token é gerado por um provedor externo, SERPRO, que o app não controla; validação de assinatura exigiria a chave pública do SERPRO, não documentada). Registrar a limitação ao mover a função, não expandir o escopo para "corrigir" segurança de um problema pré-existente não pedido pela fase. |

### Known Threat Patterns for este stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|-----------------------|
| Token JWT aceito sem verificação de assinatura (spoofing de `exp`) | Tampering | Já é um Concern pré-existente (CONCERNS.md); esta fase só relocaliza a função — documentar explicitamente no docstring da função movida que ela é "informativa, não é validação de segurança" (mitigação documental, não de código, dado o escopo da fase) |
| Divisão por zero em `simplificar_similares` se `alvo=0` | Denial of Service (local, não remoto) | Guarda condicional antes da divisão — cobrir com teste pytest (ver Pitfall 2) |

## Sources

### Primary (HIGH confidence)
- Leitura direta de `skills/licitacao-publica/scripts/srp_main.py`, `precos_abertos.py`, `srp_por_item.py`, `fase1_carpintaria_precos.py` (código-fonte completo, nesta sessão)
- `docs/pncp_pesquisa_metodologia.md` — algoritmo de seleção de fontes documentado como regra de domínio
- `.planning/codebase/ARCHITECTURE.md`, `CONCERNS.md`, `STRUCTURE.md`, `CONVENTIONS.md` — mapeamento prévio do codebase
- `build.sh` (lido nesta sessão) — confirma empacotamento por `skills/*/`
- Verificação ao vivo: `pip index versions pytest` → 9.1.1; `pip index versions openpyxl` → 3.1.5; `pip install --dry-run pytest` → `externally-managed-environment`
- `gsd-tools query package-legitimacy check --ecosystem pypi` para pytest/openpyxl/unidecode/requests (nesta sessão)
- Confirmação ao vivo de `~/.claude/skills/licitacao-publica-v2/` (existe, sem `scripts/`, mesmo frontmatter `name:` do skill do repo)

### Secondary (MEDIUM confidence)
- `.planning/research/SUMMARY.md` — research de projeto já classifica esta fase como "padrões estabelecidos, codebase mapeado" (research-phase dispensável) e já lista os mesmos 4 arquivos e pitfalls

### Tertiary (LOW confidence)
- Recomendação de `pytest` como test runner — conhecimento geral de treinamento, não confirmado por doc oficial consultada nesta sessão (mas existência/versão confirmada no registro PyPI)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — nenhuma tecnologia nova, apenas pytest como test runner (escolha de baixo risco)
- Architecture: HIGH — baseada em leitura direta e completa dos 4 arquivos-alvo, não em inferência
- Pitfalls: HIGH — pitfalls 1, 2, 4 são observados diretamente no código/ambiente; pitfall 3 é achado de auditoria de docs vs. código

**Research date:** 2026-07-06
**Valid until:** 30 dias (refatoração interna estável; risco de mudança só se a API SERPRO/Dados Abertos mudar contrato, o que é externo a esta fase)
