#!/usr/bin/env bash
set -euo pipefail
D=research/delay
out=${1:?fresh output directory}
mode=${2:-check}
mkdir -p "$out"/{tables,dev,blind}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
compare_delay(){
    if [[ $1 == *.gz ]]; then
        gzip -t "$D/$1" "$out/$1"
        cmp <(gzip -dc "$D/$1") <(gzip -dc "$out/$1")
    else
        cmp "$D/$1" "$out/$1"
    fi
}
bash "$D/build.sh" "$out"
bash "$D/outer.sh" "$out"
bash "$D/retro.sh" "$out"
if [[ $mode != trial ]]; then
    python3 "$D/public7.py" "$out" "$out/tables/dev"
    python3 "$D/classes.py" "$out/tables/dev"
    python3 "$D/follow7.py" "$out" "$out/tables/dev" "$out/tables/track"
    python3 "$D/history7.py" "$out/tables" "$out/dev" "$out"
    python3 "$D/certs7.py" "$out" "$out/dev"
    python3 "$D/triples.py" "$out/tables" "$out" "$out/dev"
    for p in visits.csv losses.csv history.json conflicts.json triples.json triple.gz;do compare_delay "dev/$p";done
    if [[ $mode == theory ]];then exit 0;fi
fi
cp "$D"/blind/draw.json "$out/blind/"
if [[ $mode == --generate ]]; then
    bash "$D/build.sh" "$out" host
    python3 "$D/trial7.py" repeat "$out" "$out/blind"
    python3 - "$out/blind" "$D/blind" <<'PY'
import json,gzip,sys
from pathlib import Path
def norm(f):
    rows=[json.loads(r) for r in gzip.decompress(f.read_bytes()).splitlines()]
    for r in rows:
        if isinstance(r,dict):r.pop('wall_us',None)
    return rows
for f in Path(sys.argv[2]).glob('[0-9]*.gz'):
    assert norm(f)==norm(Path(sys.argv[1])/f.name),f
PY
else
    [[ $mode == check || $mode == trial ]]
    cp "$D"/blind/[0-9]*.gz "$out/blind/"
fi
python3 "$D/score7.py" "$out/blind" "$out" "$out/blind"
for p in games.csv summary.json;do compare_delay "blind/$p";done
python3 "$D/ceiling.py" "$out/blind" "$out" "$out/blind"
for p in exit.csv exit.gz;do compare_delay "blind/$p";done
python3 "$D/retro.py" "$out/blind" "$out" "$out/blind"
python3 "$D/cross12.py" "$out/blind" "$out" "$out/blind"
for p in retro.csv retro.gz retro-keys.gz cross.csv;do compare_delay "blind/$p";done
python3 "$D/retro.py" "$out/blind" "$out" "$out/blind" tight
for p in tight.csv tight.gz tight-keys.gz;do compare_delay "blind/$p";done
python3 "$D/attribution.py" "$out/blind"
compare_delay blind/attribution.csv
echo 'Recorded checks matched.'
