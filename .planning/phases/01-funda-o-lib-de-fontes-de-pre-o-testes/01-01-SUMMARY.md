---
phase: 01-funda-o-lib-de-fontes-de-pre-o-testes
plan: 01
subsystem: infra
tags: [venv, pytest, pep-668, skills, lib-04]
requires: []
provides:
  - ".venv/ com pytest 9.1.1 + openpyxl + requests (ambiente de teste isolado)"
  - "Skill global obsoleta ~/.claude/skills/licitacao-publica-v2 removida (LIB-04)"
affects:
  - "01-02"
  - "01-03"
  - "01-04"
tech-stack:
  added: [pytest 9.1.1]
  patterns:
    - ".venv na raiz do repo contorna PEP 668 externally-managed"
key-files:
  created: []
  modified: [.gitignore]
decisions:
  - "unidecode NÃO instalado — dependência fantasma (nenhum import no repo; norm() usa unicodedata stdlib)"
  - "Remoção da skill global exigiu aprovação direta do usuário na sessão principal (classificador de permissões bloqueou rm/mv em ~/.claude vindos do agente)"
metrics:
  duration: "~15 min (incluindo 2 gates humanos)"
  completed: "2026-07-07"
status: complete
---

# Phase 01 Plan 01: Ambiente de teste (.venv) + remoção da skill global obsoleta Summary

Ambiente de teste isolado criado em `.venv/` (pytest 9.1.1 + openpyxl + requests, contornando PEP 668) e skill global obsoleta `~/.claude/skills/licitacao-publica-v2` removida com aprovação direta do usuário (LIB-04).

## Tarefas executadas

| Task | Nome | Resultado | Commit |
|------|------|-----------|--------|
| 1 | Verificar legitimidade do pytest (checkpoint blocking-human) | Aprovado pelo usuário. PyPI confirma: mantido por pytest-dev, github.com/pytest-dev/pytest, 192 releases desde 2010-11-25, versão 9.1.1 estável | — |
| 2 | Criar .venv e instalar dependências de teste | `.venv/` criado com pytest 9.1.1, openpyxl e requests; `.venv/` adicionado ao .gitignore; unidecode não instalado | 6983cde |
| 3 | Remover skill global obsoleta licitacao-publica-v2 (LIB-04) | Identidade confirmada (`name: licitacao-publica` + sem `scripts/`), removida pelo usuário na sessão principal; skill do repo intacto | — (operação de ambiente, sem arquivos versionados) |

## Verificações finais

- `.venv/bin/python -m pytest --version` → `pytest 9.1.1` ✓
- `.venv/bin/python -c "import openpyxl, requests"` → deps OK ✓
- `git status --porcelain .venv` → vazio (gitignored) ✓
- `.venv/bin/pip show unidecode` → código != 0 (não instalado) ✓
- `test ! -e ~/.claude/skills/licitacao-publica-v2` → removida OK ✓
- `skills/licitacao-publica/SKILL.md` + `skills/licitacao-publica/scripts/` → intactos ✓

## Deviations from Plan

### Ajustes de execução

**1. [Gate de permissão] Remoção da skill global exigiu ação direta do usuário**
- **Found during:** Task 3
- **Issue:** O classificador de permissões do Claude Code negou tanto `rm -rf ~/.claude/skills/licitacao-publica-v2` (destruição irreversível fora do repo) quanto a alternativa reversível `mv` para backup (self-modification do diretório de skills do agente), pois a aprovação havia chegado via mensagem de coordenador, não do usuário diretamente.
- **Fix:** Checkpoint human-action devolvido; usuário executou a remoção na sessão principal com verificação de identidade prévia (frontmatter `name: licitacao-publica` + ausência de `scripts/`). Remoção re-verificada por este agente (`test ! -e` → OK).
- **Files modified:** nenhum arquivo versionado
- **Commit:** —

Fora isso, o plano executou exatamente como escrito.

## Threat model — disposição

| Threat ID | Mitigação aplicada |
|-----------|--------------------|
| T-01-SC (supply chain pytest) | Checkpoint blocking-human cumprido: PyPI verificado (pytest-dev, 15+ anos de releases, sem typosquat) antes do install; openpyxl/requests pré-existentes |
| T-01-RM (rm alvo errado) | Identidade dupla confirmada antes da remoção (colisão de `name:` + ausência de `scripts/`); skill do repo verificado intacto após |

## Known Stubs

Nenhum — plano não cria código de produto.

## Self-Check: PASSED
