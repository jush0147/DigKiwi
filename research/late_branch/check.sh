#!/usr/bin/env bash
# Run from any directory. Requires the pinned reconstructor on PYTHONPATH.
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
d=$(mktemp -d)
echo "scratch $d"
case ${1:-audit} in
  full)
    (cd ../.. && bash research/late_branch/build.sh "$d/bin")
    python3 register_late.py repeat "$d/bin"
    ;;
  audit) ;;
  *) echo 'usage: bash check.sh [audit|full]' >&2; exit 2 ;;
esac
python3 score.py "$d/results"
node audit.mjs blind 64 >"$d/results/replay.json"
python3 second_check.py >"$d/results/second.json"
python3 ../last_chance/rotations.py >"$d/rules.h"
g++ -I"$d" -std=c++17 -O3 -march=native -DSMALL ../row_frontier/frontier.cpp -o "$d/front"
enumerate() { "$d/front" 1 2 1 1 1 10000000 10000000 1000000; }
python3 verify_sets.py inputs 24 | enumerate >"$d/subset"
python3 verify_sets.py check 24 "$d/subset" >"$d/results/verified.txt"
python3 exits.py inputs 64 | enumerate >"$d/first"
python3 exits.py check 64 "$d/first" "$d/results" >"$d/results/exits.json"
python3 chase.py make "$d/first" | "$d/front" 2 3 3 1 1 1000000 3000000 6 >"$d/next"
python3 chase.py combos "$d/first" "$d/next" >"$d/groups"
node chase.mjs "$d/groups" >"$d/results/chase.json"
python3 chase_check.py "$d/results/chase.json" >"$d/results/chase-check.json"
python3 public.py "$d/first" | node public.mjs >"$d/results/public.jsonl"
python3 orders.py | "$d/front" 2 3 3 1 1 10000000 30000000 1000000 >"$d/results/orders.txt"
node orders.mjs "$d/results/orders.txt" >"$d/results/orders.json"
python3 concrete.py "$d/results/public.jsonl" "$d/results/orders.json" >"$d/results/concrete.json"
python3 figure.py "$d/results/milestones.csv" >"$d/results/lead.svg"
for f in results/*.json results/*.csv results/*.txt results/*.jsonl results/*.svg; do cmp "$f" "$d/$f"; done
for f in first next subset; do gzip -cd "results/$f.txt.gz" | cmp - "$d/$f"; done
echo 'All tables, paths and checks reproduced.'
