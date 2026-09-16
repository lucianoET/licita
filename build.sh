#!/usr/bin/env bash
# Empacota cada skill canônica de skills/ como <nome>.skill (zip) em dist/.
# O .skill é a forma distribuível; skills/<nome>/ é a fonte canônica.
# Só entram diretórios com SKILL.md VERSIONADO no git — rascunhos, cópias
# antigas (ex.: *-v2) e pastas soltas ficam de fora.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p dist
n=0
for dir in skills/*/; do
  name="$(basename "$dir")"
  if ! git ls-files --error-unmatch "skills/$name/SKILL.md" >/dev/null 2>&1; then
    echo "· ignorado: skills/$name (sem SKILL.md versionado)" >&2
    continue
  fi
  out="dist/${name}.skill"
  rm -f "$out"
  ( cd skills && zip -rq "../$out" "$name" -x '*/__pycache__/*' '*.pyc' )
  echo "✓ $out"
  n=$((n+1))
done
[ "$n" -gt 0 ] || { echo "nenhuma skill empacotada" >&2; exit 1; }
