#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
d=$(mktemp -d)
echo "Evidence directory $d"
case ${1:-audit} in
    full)
        python3 ../last_chance/rotations.py >"$d/rules.h"
        g++ -I"$d" -std=c++17 -O3 -march=native -DSMALL ../row_frontier/frontier.cpp -o "$d/front"
        python3 inputs.py >"$d/all"
        head -n 162 "$d/all" >"$d/shapes"
        tail -n +163 "$d/all" | split -d -l 1272 - "$d/batch"
        jobs=()
        for f in "$d"/batch??; do
            cat "$d/shapes" "$f" | "$d/front" 2 3 2 1 1 100000000 200000000 100000 >"$f.paths" &
            jobs+=($!)
        done
        for pid in "${jobs[@]}"; do wait "$pid"; done
        python3 group.py "$d"/batch??.paths >"$d/unique"
        gzip -cd results/unique.jsonl.gz | cmp - "$d/unique"
        bash panel.sh "$d"
        gzip -cd results/windows.jsonl.gz | cmp - "$d/allpanel"
        ;;
    audit)
        gzip -cd results/unique.jsonl.gz >"$d/unique"
        gzip -cd results/windows.jsonl.gz >"$d/allpanel"
        python3 panel_check.py "$d/allpanel" >"$d/panel.json"
        ;;
    *) echo 'Use bash check.sh [audit | full]' >&2; exit 2;;
esac
cmp results/panel.json "$d/panel.json"
node motion.mjs "$d/unique" >"$d/keys"
gzip -cd results/keys.jsonl.gz | cmp - "$d/keys"
python3 solve.py "$d" >"$d/solution.json"
cmp results/solution.json "$d/solution.json"
gzip -cd results/routes.json.gz | cmp - "$d/routes.json"
cmp results/policies.csv "$d/policies.csv"
python3 audit.py "$d" >"$d/audit.json"
cmp results/audit.json "$d/audit.json"
echo Verified
