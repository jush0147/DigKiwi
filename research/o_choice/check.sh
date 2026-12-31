#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
d=$(mktemp -d)
echo "Evidence directory $d"
equal() { cmp "results/$1" "$d/$1"; }
node run.mjs >"$d/run"
gzip -cd results/public.jsonl.gz | cmp - "$d/run"
node select.mjs >"$d/roots.json"
equal roots.json
node census.mjs "$d/run" "$d/inputs" >"$d/upper"
g++ -std=c++17 -O3 -Wall -Wextra -march=native overlay.cpp -o "$d/overlay"
"$d/overlay" 0 0 <"$d/inputs" >"$d/plain" 2>"$d/separate.txt"
"$d/overlay" 1 0 <"$d/inputs" >"$d/shared" 2>"$d/shared.txt"
equal separate.txt
equal shared.txt
for k in plain shared;do
    awk '{$7="";print}' "$d/$k" | sort >"$d/$k.sorted"
done
cmp "$d/plain.sorted" "$d/shared.sorted"
node verify_routes.mjs "$d/run" "$d/shared" >"$d/checked"
cmp results/routes.txt "$d/checked"
python3 facts.py "$d" >"$d/facts.json"
equal facts.json
node cases.mjs >"$d/cases.json"
equal cases.json
python3 witness.py "$d/cases.json" >"$d/second.json"
equal second.json
python3 figure.py "$d/cases.json" >"$d/entrance.svg"
equal entrance.svg
python3 report.py "$d" >"$d/paired.json"
equal paired.csv
equal paired.json
python3 handoff.py "$d" >"$d/handoff.json"
equal handoff.json
equal handoff.csv
python3 transfer.py "$d" >"$d/transfer.json"
equal transfer.json
equal transfer.csv
python3 curve.py "$d/transfer.json" >"$d/curve.svg"
equal curve.svg
python3 debt.py "$d" >"$d/debt.json"
equal debt.json
equal debt.csv
equal endpoints.json
node reversal.mjs >"$d/reversal-routes.json"
gzip -cd results/reversal-routes.json.gz | cmp - "$d/reversal-routes.json"
python3 reversal.py "$d/reversal-routes.json" >"$d/reversal.json"
equal reversal.json
case ${1:-audit} in
    audit) ;;
    full)
        (cd ../.. && bash research/exit_control/switch_build.sh "$d")
        python3 trial.py repeat "$d/switch-host"
        python3 follow.py repeat "$d/switch-host"
        ;;
    *) echo 'Use bash check.sh [audit | full]' >&2; exit 2;;
esac
echo "Verified. Optional timing: python3 bench.py $d/overlay $d/inputs"
