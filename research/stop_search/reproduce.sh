#!/usr/bin/env bash
# Run at repository root with jstris-replay-reconstructor on PYTHONPATH.
set -euo pipefail
J=research/stop_search
W=$(mktemp -d)
echo "Output at $W"
g++ -std=c++20 -O3 -march=native -Wall -Wextra "$J/prove.cpp" -o "$W/solve"
for group in results blind; do
  dst=$W/$group
  mkdir -p "$dst"
  if [[ $group == blind ]]; then
    cp "$J"/blind/{draw.json,*.jsonl.gz} "$dst/"
    node "$J/baseline.mjs" "$dst"
    cmp "$J/blind/host.json" "$dst/host.json"
  fi
  python3 "$J/evaluate.py" "$W/solve" "$dst"
  python3 "$J/confirm.py" "$dst"
  python3 "$J/summary.py" "$dst"
  for f in verified.json reference.csv; do cmp "$J/$group/$f" "$dst/$f"; done
  cmp <(gzip -cd "$J/$group/paths.gz") <(gzip -cd "$dst/paths.gz")
  # Each timing row has four fields followed by nanoseconds, then no timings.
  cmp <(cut -d, -f1-4,6- "$J/$group/timing.csv") <(cut -d, -f1-4,6- "$dst/timing.csv")
done
echo "All work counters, decisions and replay checks match. Times are machine dependent."
