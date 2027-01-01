#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
d=$(mktemp -d)
echo "Writing checks to $d"
case "${1:-audit}" in
    audit) ;;
    replay) python3 trials.py audit "${2:?directory with late-host}" ;;
    full)
        (cd ../.. && bash research/late_branch/build.sh "$d/bin")
        python3 trials.py repeat "$d/bin" ;;
    *) echo 'usage: check.sh [audit | replay BIN_DIR | full]' >&2;exit 2 ;;
esac
python3 report.py "$d" > "$d/summary.json"
python3 certify.py > "$d/verification.json"
node frontier.mjs > "$d/frontier.json"
g++ -std=c++17 -O3 ../lifeline/unrestricted.cpp -o "$d/outer"
python3 independent.py emit | "$d/outer" > "$d/outer.txt"
python3 independent.py check "$d/outer.txt" "$d/frontier.json" > "$d/proof.json"
python3 frontier_check.py "$d/frontier.json" > "$d/frontier_check.json"
python3 signals.py "$d/frontier.json" "$d/proof.json" > "$d/signals.json"
python3 figure.py "$d/frontier.json" > "$d/deadlines.svg"
node small.mjs > "$d/small.jsonl"
python3 small.py "$d/small.jsonl" > "$d/small.json"
for f in results/*.csv results/*.json results/*.svg;do cmp "$f" "$d/${f#results/}";done
echo 'All certificate checks passed'
