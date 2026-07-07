---
phase: 01-funda-o-lib-de-fontes-de-pre-o-testes
plan: 02
subsystem: pricing-lib
tags: [python, stdlib, jwt, base64, statistics, precos-abertos]

# Dependency graph
requires:
  - phase: 01-funda-o-lib-de-fontes-de-pre-o-testes (Plano 01)
    provides: ".venv/ na raiz com pytest 9.1.1 + openpyxl + requests"
provides:
  - "pa._parse_preco_br(s) -> float | None, importável de precos_abertos.py"
  - "pa.decode_jwt_exp(token) -> float, importável de precos_abertos.py"
  - "guarda de zero-division em simplificar_similares"
affects: [01-03, 01-04, srp_main.py, srp_por_item.py, fase1_carpintaria_precos.py]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Funções puras (sem I/O) agrupadas no bloco estatisticas/compor_mediana/simplificar_similares de precos_abertos.py"
    - "JWT decode informativo apenas (sem verificação de assinatura), docstring de aviso obrigatório"

key-files:
  created: []
  modified:
    - skills/licitacao-publica/scripts/precos_abertos.py

key-decisions:
  - "Padding de base64 no decode_jwt_exp usa `-len(raw) % 4` em vez do `4 - len(raw) % 4` visto nas fontes originais — evita adicionar 4 caracteres de padding quando o payload já está alinhado a múltiplo de 4, o que causaria erro em alguns decoders (correção incidental durante a unificação, sem mudança de contrato)."
  - "Guarda de zero-division em simplificar_similares mantida mesmo sendo hoje redundante com o filtro `com = [i for i in itens if i.get('alvo') and ...]` (que já exclui alvo=0/None da lista iterada) — defensiva para o caso de esse filtro externo ser alterado no futuro, conforme instruído no PATTERNS.md."

patterns-established:
  - "decode_jwt_exp(token) -> float: contrato único de decode JWT informativo para os 3 scripts que hoje reimplementam isso (Plano 03 vai trocar as chamadas locais por pa.decode_jwt_exp)"

requirements-completed: [LIB-01]

coverage:
  - id: D1
    description: "_parse_preco_br disponível em precos_abertos.py, importável como pa._parse_preco_br, lógica idêntica à origem (srp_main.py)"
    requirement: "LIB-01"
    verification:
      - kind: unit
        ref: "python -c \"import precos_abertos as pa; assert pa._parse_preco_br('1.234,56')==1234.56 ...\" (comando de verify do Task 1)"
        status: pass
    human_judgment: false
  - id: D2
    description: "decode_jwt_exp disponível em precos_abertos.py, tolerante a prefixo Bearer e a token inválido, com aviso de segurança explícito no docstring (não valida assinatura)"
    requirement: "LIB-01"
    verification:
      - kind: unit
        ref: "python -c \"import precos_abertos as pa; r=pa.decode_jwt_exp(tok); assert 500 < r <= 600 ...\" (comando de verify do Task 2)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Guarda de zero-division em simplificar_similares; --selftest permanece verde (regressão-zero das asserções existentes)"
    requirement: "LIB-01"
    verification:
      - kind: unit
        ref: "python skills/licitacao-publica/scripts/precos_abertos.py --selftest"
        status: pass
      - kind: unit
        ref: "python -c \"pa.simplificar_similares([...alvo=0...]); print('no zerodiv')\" (comando de verify do Task 3)"
        status: pass
    human_judgment: false

duration: 12min
completed: 2026-07-06
status: complete
---

# Phase 1 Plan 2: Elevar precos_abertos.py a lib compartilhada Summary

**precos_abertos.py ganha `_parse_preco_br` e `decode_jwt_exp` como funções puras públicas, mais uma guarda defensiva contra divisão por zero em `simplificar_similares` — base para os Planos 03 (unificação de chamadas em srp_main.py/srp_por_item.py/fase1_carpintaria_precos.py) e 04 (testes).**

## Performance

- **Duration:** ~12 min
- **Tasks:** 3
- **Files modified:** 1 (`skills/licitacao-publica/scripts/precos_abertos.py`)

## Accomplishments
- `pa._parse_preco_br(s)` movida (lógica idêntica, sem mudança de comportamento) de `srp_main.py` para `precos_abertos.py`, agora importável como lib
- `pa.decode_jwt_exp(token)` nova, unificando as duas implementações divergentes (`srp_main.py::decode_jwt/token_valido` com `base64.b64decode`, e `fase1_carpintaria_precos.py::check_token` com `base64.urlsafe_b64decode`), com docstring de aviso de segurança (ASVS V6 — informativo, não valida assinatura)
- `simplificar_similares` protegida contra `ZeroDivisionError` quando `grupo[0]["alvo"]` é falsy, sem alterar nenhum resultado do `--selftest` existente

## Task Commits

Each task was committed atomically:

1. **Task 1: Adicionar _parse_preco_br a precos_abertos.py** - `fc5d643` (feat)
2. **Task 2: Adicionar decode_jwt_exp unificando o decode de JWT** - `269bf2d` (feat)
3. **Task 3: Guarda de divisão por zero em simplificar_similares + selftest verde** - `288a597` (fix)

_Nenhuma tarefa envolveu TDD (RED/GREEN/REFACTOR); tarefas de código puro com verify inline via `.venv/bin/python -c`._

## Files Created/Modified
- `skills/licitacao-publica/scripts/precos_abertos.py` — +2 funções puras (`_parse_preco_br`, `decode_jwt_exp`), imports `base64`/`time` acrescentados, guarda de zero-division em `simplificar_similares`

## Decisions Made
- Padding de base64 em `decode_jwt_exp` calculado como `-len(raw) % 4` (0 quando já alinhado) em vez do `4 - len(raw) % 4` das duas fontes originais — evita padding excedente quando o payload já é múltiplo de 4 bytes. Fix incidental durante a unificação (Rule 1), sem mudar o contrato de retorno (segundos restantes, negativo = expirado/inválido).
- Guarda de zero-division em `simplificar_similares` implementada literalmente como instruído no PATTERNS.md (`perto` só calculado quando `grupo[0].get("alvo")` é truthy), mesmo que o filtro externo `com = [i for i in itens if i.get("alvo") and ...]` já hoje impeça `grupo[0]["alvo"] == 0` de entrar no loop — mantida por ser defensiva e ser exatamente o que o plano pediu (T-02-DOS do threat model).

## Deviations from Plan

None - plan executado exatamente como escrito. As duas observações acima (padding de base64, guarda redundante-mas-instruída) são ajustes menores dentro do escopo literal das tasks, não desvios de escopo.

## Issues Encountered
Nenhum. O verify manual do Task 3 (`alvo=0` nos dois itens) confirmou que o código já não lançava `ZeroDivisionError` mesmo antes da guarda — porque o filtro `com = [...]` já exclui itens com `alvo` falsy da lista iterada. A guarda foi adicionada mesmo assim por ser explicitamente requerida pelo plano/threat model (defesa em profundidade caso o filtro externo mude no futuro).

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plano 03 pode agora trocar as implementações locais de `_parse_preco_br`/`decode_jwt`/`token_valido`/`check_token` em `srp_main.py` e `fase1_carpintaria_precos.py` por chamadas a `pa._parse_preco_br`/`pa.decode_jwt_exp`.
- Plano 04 pode escrever testes diretamente contra as 3 funções puras (`_parse_preco_br`, `decode_jwt_exp`, guarda de `simplificar_similares`) sem depender de rede.
- Nenhum bloqueio identificado.

---
*Phase: 01-funda-o-lib-de-fontes-de-pre-o-testes*
*Completed: 2026-07-06*

## Self-Check: PASSED

- FOUND: skills/licitacao-publica/scripts/precos_abertos.py
- FOUND: .planning/phases/01-funda-o-lib-de-fontes-de-pre-o-testes/01-02-SUMMARY.md
- FOUND commit: fc5d643
- FOUND commit: 269bf2d
- FOUND commit: 288a597
