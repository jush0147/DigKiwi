#!/usr/bin/env bash
set -euo pipefail
D=research/equal_time
V=${1:?provide a fresh build directory}
mkdir -p "$V/check"
src=$D/blind
if [[ ${2:-} == --generate ]]; then
    bash "$D/reroute_build.sh" "$V"
    src=$V/generated
    mkdir -p "$src"
    cp "$D/blind/draw.json" "$src/"
    python3 "$D/reroute.py" repeat "$V" "$src"
    python3 - "$src" "$D/blind" <<'PY'
from pathlib import Path
import sys,gzip,json
src,old=map(Path,sys.argv[1:])
for p in old.glob('*.gz'):
    def normalized(name):
        lines=[json.loads(r) for r in gzip.decompress(name.read_bytes()).splitlines()]
        for item in lines:
            if isinstance(item,dict):item.pop('wall_us',None)
        return lines
    assert normalized(src/p.name)==normalized(p),p
PY
else
    bash "$D/single_build.sh" "$V"
fi
python3 "$D/blind_check.py" "$src" "$V" "$V/check"
cmp "$V/check/summary.json" "$D/blind/summary.json"
cmp "$V/check/games.csv" "$D/blind/games.csv"
python3 "$D/delay.py" "$D" "$V/check"
cmp "$V/check/delay.svg" "$D/delay.svg"
bash "$D/window.sh" "$V" "$V/check"
python3 "$D/bound_test.py" "$D/blind" "$V/check"
cmp "$V/check/window.csv" "$D/blind/window.csv"
cmp "$V/check/bounds.csv" "$D/blind/bounds.csv"
cmp <(gzip -cd "$V/check/window.gz") <(gzip -cd "$D/blind/window.gz")
