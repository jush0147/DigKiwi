#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
d=$(mktemp -d)
echo "Evidence directory $d"
equal() { cmp "results/$1" "$d/$1"; }
build() { g++ -std=c++17 -O3 -Wall -march=native -I"$d" frontier.cpp "$@"; }
python3 ../last_chance/rotations.py >"$d/rules.h"
build -DSMALL -o "$d/small"
build -o "$d/frontier"
for t in 129 130 131; do python3 ../last_chance/make.py "$t" >"$d/$t"; done
case ${1:-audit} in
    audit)
        for v in full131 r130 r129 ab40 ab41 ab50 ab51 nocache static; do cp "results/$v" "$d/"; done
        ;;
    full)
        solve() {
            local name=$1 t=$2
            shift 2
            "$d/frontier" "$@" <"$d/$t" >"$d/$name"
            equal "$name"
        }
        solve full131 131 4 5 2 1 1 500000000 800000000 20
        solve r130 130 4 5 2 1 1 500000000 800000000 20 2 3 1 -1
        solve r129 129 4 5 2 1 1 500000000 800000000 20 4 1 4 -1
        probe() { solve "$1" 131 "$2" "$3" 2 "$4" "$5" 80000000 140000000 20 6 2 6 0; }
        probe ab40 4 4 1 0
        probe ab41 4 4 1 1
        probe ab50 4 5 1 0
        probe ab51 4 5 1 1
        probe nocache 4 5 0 1
        probe static 5 5 1 1
        ;;
    *) echo "Use bash check.sh [audit | full]" >&2;exit 2;;
esac
(cd ../lifeline && python3 archive.py | cmp - results/source.json && node replay.mjs | cmp - results/160.tsv)
python3 stock.py >"$d/stock.json"
python3 surface.py >"$d/surface.csv"
python3 forced.py "$d/surface.csv" >"$d/forced.json"
python3 routes.py "$d/surface.csv" | node examples.mjs >"$d/examples.json"
for v in stock.json surface.csv forced.json examples.json; do equal "$v"; done
python3 -c 'import sys; sys.path.insert(0,"../last_chance"); from make import emit,panel; emit(panel())' >"$d/panel"
for cfg in 40 41 50 51; do
    "$d/small" 4 "${cfg:0:1}" 2 1 "${cfg:1:1}" 100000000 800000000 1000000 <"$d/panel" >"$d/reg$cfg"
done
python3 audit.py "$d" >"$d/audit.json"
equal windows.csv
equal audit.json
echo "Verified $d"
