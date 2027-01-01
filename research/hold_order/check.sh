#!/usr/bin/env bash
# Run from a complete checkout with the pinned replay engine on PYTHONPATH.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
d=$(mktemp -d)
echo "Audit artifacts in $d"
mkdir "$d/results"
case "${1:-audit}" in
  full)
    (cd ../.. && bash research/late_branch/build.sh "$d/bin" &&
        python3 research/hold_order/trials.py repeat "$d/bin/digkiwi-play") ;;
  audit) ;;
  *) echo 'usage: check.sh [audit|full]' >&2; exit 2 ;;
esac
python3 report.py "$d/results" > "$d/results/summary.json"
python3 theorem.py > "$d/results/theorem.json"
g++ -std=c++17 -O3 -Wall -Wextra upper.cpp -o "$d/upper"
node examples.mjs > "$d/examples"
python3 recheck.py check "$d/examples" > "$d/results/check.json"
python3 recheck.py input "$d/examples" | "$d/upper" > "$d/results/upper.txt"
echo 'Checked three-letter witnesses'
node widths.mjs > "$d/four"
python3 four.py input "$d/four" | "$d/upper" > "$d/results/upper4.txt"
python3 four.py check "$d/four" "$d/results/upper4.txt" > "$d/results/four.json"
echo 'Checked four-letter witnesses'
node margin.mjs "$d/four" > "$d/margin"
python3 margin_check.py input | "$d/upper" > "$d/results/geom.txt" 2>"$d/T"
python3 margin_check.py check "$d/margin" "$d/results/geom.txt" "$d/T" > "$d/results/margin.json"
python3 choices.py "$d/results/margin.json" > "$d/results/choices.csv"
python3 limit.py input | "$d/upper" > "$d/results/limit.txt"
python3 limit.py check "$d/results/limit.txt" "$d/margin" > "$d/results/limit.json"
python3 chart.py "$d/margin" "$d/results/margin.json" > "$d/results/paths.svg"
for f in results/*.json results/*.csv results/*.txt results/*.svg; do cmp "$f" "$d/$f"; done
for f in examples four margin; do gzip -cd "results/$f.jsonl.gz" | cmp - "$d/$f"; done
echo 'Hold-order checks passed'
