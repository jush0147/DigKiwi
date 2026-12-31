#!/bin/bash
# Every case of search.sh, skipping those already in results/search.csv; the exact values are deleted when large
cd "$(dirname "$0")"; T=${TMP_DIR:-/tmp/claude-0/s/233173974209/scratchpad/nv}
while pgrep -f "[b]atch.sh$" | xargs -r ps -o args= -p | grep -q "\./batch.sh"; do sleep 20; done
while read -r W H K M n f; do
  o=free; [ -n "$f" ] && o=bag
  grep -q "^$o,$W,$H,$K,$M," results/search.csv 2>/dev/null && continue
  ./search.sh $W $H $K $M $n $f > $T/now.csv && cat $T/now.csv >> results/search.csv
  find $T -name "$W$H$K$M$o.v" -size +300M -delete
done <<'L'
4 3 1 1 4000000
4 3 2 1 4000000
4 3 3 1 2000000
4 3 4 1 1000000
4 3 5 1 500000
4 3 2 2 4000000
4 3 3 2 2000000
4 3 4 2 1000000
4 3 3 3 1000000
4 3 4 3 500000
4 4 1 1 4000000
4 4 2 1 2000000
4 4 3 1 1000000
4 4 4 1 500000
4 4 2 2 2000000
4 4 3 2 1000000
4 4 3 3 500000
5 3 1 1 2000000
5 3 2 1 1000000
5 3 3 1 500000
5 3 4 1 200000
5 3 2 2 1000000
5 3 3 2 300000
5 4 1 1 1000000
5 4 2 1 500000
5 4 2 2 300000
6 3 1 1 1000000
6 3 2 1 500000
6 3 3 1 200000
6 3 2 2 300000
4 3 2 1 2000000 -DBAG
4 3 3 1 1000000 -DBAG
4 3 3 2 1000000 -DBAG
4 3 4 1 500000 -DBAG
5 3 2 1 500000 -DBAG
L
