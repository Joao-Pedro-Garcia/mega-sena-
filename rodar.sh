#!/usr/bin/env bash
# MEGA SENA QUANT PRO: um comando só.
#   ./rodar.sh                     -> usa dados/megasena.csv (baixa da Caixa se faltar)
#   ./rodar.sh Mega-Sena.xlsx      -> importa a planilha oficial da Caixa e roda
#   N=10000000 ./rodar.sh          -> avalia 10 milhões de combinações (padrão 2 milhões)
set -euo pipefail
cd "$(dirname "$0")"
MSQ=".claude/skills/mega-sena/scripts/msq.py"
if [ $# -ge 1 ]; then python3 "$MSQ" importar "$1"; fi
if [ ! -f dados/megasena.csv ]; then python3 "$MSQ" baixar; fi
python3 "$MSQ" validar
python3 "$MSQ" tudo --k 5 --n "${N:-2000000}"
