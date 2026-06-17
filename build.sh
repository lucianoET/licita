#!/usr/bin/env bash
# Empacota cada skill em skills/ como um <nome>.skill (zip) em dist/.
# O .skill é a forma distribuível; skills/<nome>/ é a fonte canônica.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p dist
for dir in skills/*/; do
  name="$(basename "$dir")"
  out="dist/${name}.skill"
  rm -f "$out"
  ( cd skills && zip -rq "../$out" "$name" -x '*/__pycache__/*' '*.pyc' )
  echo "✓ $out"
done
