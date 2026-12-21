#!/usr/bin/env bash
# Run from the repository root. PYTHONPATH must include the pinned replay library.
set -euo pipefail
R=research/exit_cost
W=$(mktemp -d)
echo "Output in $W"
for file in cost frontier causal; do
  g++ -std=c++20 -Wall -Wextra -O3 -march=native "$R/$file.cpp" -o "$W/$file"
done
python3 "$R/case.py" "$W"
node "$R/replay.mjs" "$W"
python3 "$R/figure.py" "$W"
python3 "$R/check.py" "$W"
python3 "$R/measure.py" "$W/cost" "$W"
python3 "$R/close.py" "$W" "$W/cost"
for n in 9 10 11 12; do
  python3 "$R/frontier.py" "$W/frontier" "$n" "$W"
done
python3 "$R/analyze.py" "$W"
for n in 9 10 11; do
  python3 "$R/causal.py" "$W/causal" "$W" "$n"
done
python3 "$R/balance.py" "$W" 9 10 11
python3 "$R/regression.py" "$W" "$W/frontier"
for f in "$R"/results/*; do
  if [[ ${f##*/} != timing.csv ]]; then cmp "$f" "$W/${f##*/}"; fi
done
echo 'All non-timing artifacts match.'
