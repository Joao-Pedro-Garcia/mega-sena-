#!/usr/bin/env bash
# MEGA SENA QUANT PRO: um comando só.
#   ./rodar.sh                  -> testa, analisa, avalia as 50.063.860 combinações, audita e mostra os 5 jogos
#   ./rodar.sh Mega-Sena.xlsx   -> importa antes a planilha oficial da Caixa
#   ./rodar.sh atualizar        -> força a sincronização com a Caixa (sem isso, só sincroniza a cada 20 h)
# Se for interrompido, rode de novo: ele retoma do último lote salvo.
set -euo pipefail
cd "$(dirname "$0")"
MSQ=".claude/skills/mega-sena/scripts/msq.py"
python3 -c "import numba" 2>/dev/null || pip install -q numba 2>/dev/null || echo "Aviso: sem Numba; o motor usará NumPy (mais lento, mesmo resultado)." >&2
if [ "${1:-}" = "atualizar" ]; then python3 "$MSQ" sincronizar
elif [ $# -ge 1 ]; then python3 "$MSQ" importar "$1"
else python3 "$MSQ" sincronizar --se-antigo 20 || [ -f dados/megasena.csv ]; fi   # sem rede, segue com a base local validada
python3 "$MSQ" validar
python3 "$MSQ" testar
python3 "$MSQ" tudo
