#!/usr/bin/env bash
# Keep generated evidence outside the checkout. Requires the pinned simulator.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
d=$(mktemp -d)
echo "Writing checks to $d"
case "${1:-audit}" in
    audit) ;;
    replay) python3 trials.py audit "${2:?directory with price-host}" ;;
    full)
        (cd ../.. && bash research/hidden_price/build.sh "$d/bin")
        python3 trials.py repeat "$d/bin" ;;
    *) echo 'usage: check.sh [audit | replay BIN_DIR | full]' >&2;exit 2 ;;
esac
python3 report.py "$d" > "$d/summary.json"
python3 validate.py > "$d/replay.json"
node extra.mjs > "$d/extra.jsonl"
node direct.mjs "$d/extra.jsonl" > "$d/direct.jsonl"
python3 followup.py "$d" > "$d/followup.json"
g++ -std=c++17 -O3 ../lifeline/unrestricted.cpp -o "$d/upper"
for i in 48 19 14; do
    node details.mjs "$i" > "$d/plans$i.json"
    python3 example.py "$i" emit | "$d/upper" > "$d/outer$i"
    python3 example.py "$i" filter "$d/outer$i" > "$d/legal$i.json"
    python3 proof_check.py "$i" "$d/legal$i.json" "$d/plans$i.json" > "$d/case$i.json"
done
python3 example.py 48 emit2 | "$d/upper" > "$d/extra48"
python3 example.py 48 filter2 "$d/extra48" > "$d/legal48-extra.json"
python3 sixth.py "$d/case48.json" "$d/legal48.json" "$d/legal48-extra.json" "$d/extra.jsonl" > "$d/sixth.json"
python3 figure.py "$d" > "$d/choice.svg"
for f in results/*.csv results/*.json results/*.jsonl results/*.svg;do cmp "$f" "$d/${f#results/}";done
echo 'All stored tables, examples and checks match.'
