#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
d=$(mktemp -d)
node tee.mjs > "$d/tee.json"
node examples.mjs > "$d/examples.json"
node history.mjs > "$d/history.csv"
node rejoin.mjs > "$d/rejoin.json"
python3 -B budget.py > "$d/budget.json"
node panel.mjs "$d"
python3 -B panel_budget.py "$d" > "$d/panel_budget.csv"
node audit.mjs "$d"
python3 -B verify.py "$d" > "$d/summary.json"
for f in results/*; do
  new="$d/$(basename "$f")"
  if [[ "$f" == *.gz ]]; then
    gzip -dc "$f" > "$d/expected"
    gzip -dc "$new" > "$d/observed"
    cmp "$d/expected" "$d/observed"
  else
    cmp "$f" "$new"
  fi
done
node bench.mjs > "$d/benchmark.json"
echo "Verified. Timings and regenerated evidence in $d"
