#!/bin/bash
# Predictions 11 and 12: one known piece, two known holes, every width
cd "$(dirname "$0")"; T=${TMP_DIR:-/tmp/claude-0/s/233173974209/scratchpad/nv}
while read -r W H K M n; do
  grep -q "^free,$W,$H,$K,$M," results/search.csv && continue
  ./search.sh $W $H $K $M $n > $T/now2.csv && cat $T/now2.csv >> results/search.csv
  find $T -name "$W$H$K${M}free.v" -size +300M -delete
done <<'L'
4 3 1 2 8000000
4 4 1 2 8000000
5 3 1 2 8000000
6 3 1 2 4000000
5 4 1 2 4000000
7 3 1 2 4000000
7 3 1 1 4000000
7 3 2 1 1000000
L
