#!/usr/bin/env bash
set -euo pipefail
F=research/frontier5
out=${1:?fresh temporary output directory}
mode=${2:-check}
mkdir -p "$out"/{dev,blind,forced}
bash "$F/build.sh" "$out"
check(){
    if [[ "$1" == *.gz ]]; then
        gzip -t "$F/$1" "$out/$1"
        cmp <(gzip -dc "$F/$1") <(gzip -dc "$out/$1")
    else
        cmp "$F/$1" "$out/$1"
    fi
}
python3 "$F/tree.py" "$out/dev"
python3 "$F/proofs.py" "$out" "$F/dev" "$out/dev"
for p in tree.txt order.json keys.gz; do check "dev/$p"; done
if [[ $mode == atlas ]]; then exit 0; fi
src=$F/blind
extra=()
if [[ $mode == --generate ]]; then
    bash research/equal_time/reroute_build.sh "$out"
    bash "$F/forced.sh" "$out"
    src=$out/blind
    cp "$F/blind/draw.json" "$src"
    python3 "$F/paired5.py" repeat "$out" "$src"
    python3 - "$src" "$F/blind" <<'PY'
import gzip,json,sys
from pathlib import Path
def normalized(path):
    rows=[json.loads(r) for r in gzip.decompress(path.read_bytes()).splitlines()]
    for r in rows:
        if isinstance(r,dict):r.pop('wall_us',None)
    return rows
for f in Path(sys.argv[2]).glob('[0-9]*.gz'):
    assert normalized(f)==normalized(Path(sys.argv[1])/f.name),f
PY
    extra=(--generate)
else
    [[ $mode == check ]]
    cp "$F"/forced/*.json.gz "$out/forced/"
fi
python3 "$F/outcomes.py" "$src" "$out" "$out/blind"
python3 "$F/force5.py" "$src" "$out" "$out/forced" "${extra[@]}"
for f in "$F"/forced/*.json.gz;do check "forced/$(basename "$f")";done
for p in outcomes.csv totals.json; do check "forced/$p"; done
python3 "$F/audit5.py" "$src" "$out" "$out/blind"
for p in games.csv summary.json follow.csv follow.json frontiers.gz;do check "blind/$p";done
python3 "$F/catalogue.py" "$out" "$out/dev"
for p in tree.txt order.json counts.json atlas.json {old,four,five}.{gz,csv}; do check "dev/$p";done
cp "$out/dev/tree.txt" "$out"
python3 "$F/options.py" "$out"
cp "$out/options.gz" "$out/dev/"
check dev/options.gz
python3 "$F/gate.py" "$out" "$F/dev" "$out/dev"
python3 "$F/gatecheck.py" "$src" "$out" "$out/blind"
check blind/agreement.csv
python3 "$F/exit5.py" "$src" "$out/forced" "$out" "$out/forced"
check forced/access.csv
python3 "$F/plot5.py" "$out/forced/outcomes.csv" "$out/trajectory.svg"
check trajectory.svg
echo 'Reproduction passed. Timing values vary.'
