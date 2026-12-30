#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
d=$(mktemp -d)
echo "Evidence directory $d"
build() { g++ -std=c++17 -O3 -Wall -march=native -I"$d" "$@"; }
equal() { cmp "results/$1" "$d/$1"; }
python3 rotations.py > "$d/rules.h"
build solve.cpp -o "$d/solver"
build -DSMALL solve.cpp -o "$d/small"
build bands.cpp -o "$d/bands"
build ../lifeline/unrestricted.cpp -o "$d/old_search"
case ${1:-audit} in
  audit)
    for v in geometry control motion deeper alternatives;do cp "results/$v.txt" "$d/";done
    python3 make.py 147 142 141 140 139 138 | "$d/solver" 4 2000000000 1000000 0 > "$d/short"
    head -n 12 results/geometry.txt | cmp - "$d/short"
    ;;
  full)
    python3 make.py 147 142 141 140 139 138 137 136 | "$d/solver" 4 2000000000 1000000 0 > "$d/geometry.txt"
    equal geometry.txt
    python3 make.py 136 135 134 | "$d/solver" 4 500000000 100 1 > "$d/control.txt"
    equal control.txt
    python3 make.py 137 136 135 | "$d/solver" 4 1000000000 1000 2 > "$d/motion.txt"
    equal motion.txt
    python3 make.py 134 133 | "$d/solver" 4 400000000 1000 2 > "$d/deeper.txt"
    equal deeper.txt
    build -DROOMY solve.cpp -o "$d/large"
    python3 make.py 132 | "$d/large" 4 400000000 1000 2 550000000 5 1 3 -1 > "$d/alternatives.txt"
    python3 make.py 131 | "$d/large" 4 400000000 1000 2 550000000 6 2 6 0 >> "$d/alternatives.txt"
    equal alternatives.txt
    ;;
  *) echo 'Usage: bash check.sh [audit | full]' >&2;exit 2;;
esac
node examples.mjs > "$d/examples.json"
node twins.mjs > "$d/twins.json"
python3 diagram.py "$d" > "$d/turn.svg"
python3 pocket.py > "$d/pocket.json"
node panel.mjs > "$d/panel"
python3 entries.py < "$d/panel" > "$d/entries.json"
python3 pairs.py < "$d/panel" > "$d/pairs.json"
python3 bands.py "$d/panel" | "$d/bands" > "$d/checks"
python3 bands.py "$d/panel" "$d/checks" > "$d/bands.json"
python3 audit.py "$d" > "$d/audit.json"
python3 checkpoints.py "$d" > "$d/checkpoints.json"
for v in examples.json twins.json turn.svg pocket.json entries.json pairs.json bands.json audit.json checkpoints.json;do equal "$v";done
echo "Local checks passed"
python3 -c 'from make import emit,panel;emit(panel())' > "$d/reg"
sed -E '163,$s/^([^ ]+) ([0-9]+) ([0-9]+) ([0-9]+) /\1 0 1000000000 1000000 \2 \3 \4 0 /' "$d/reg" | "$d/old_search" > "$d/old"
"$d/small" 4 1000000000 1000000 0 < "$d/reg" > "$d/reg4"
"$d/small" 0 1000000000 1000000 1 < "$d/reg" > "$d/reg1"
"$d/small" 4 1000000000 1000000 2 < "$d/reg" > "$d/reg2"
python3 compare.py "$d" > "$d/comparison.json"
equal comparison.json
equal windows.csv
echo "Verified"
