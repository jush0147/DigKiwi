#!/usr/bin/env bash
set -euo pipefail
B=research/deadline_cost
out=${1:?fresh output directory}
mode=${2:-check}
mkdir -p "$out"/{dev,blind}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
match_cost_data(){
    if [[ $1 == *.gz ]];then
        gzip -t "$B/$1" "$out/$1"
        cmp <(gzip -dc "$B/$1") <(gzip -dc "$out/$1")
    else
        cmp "$B/$1" "$out/$1"
    fi
}
if [[ $mode == --generate ]];then
    bash "$B/build.sh" "$out" host
else
    [[ $mode == check || $mode == theory ]]
    bash "$B/build.sh" "$out"
fi
for k in bounds postpone height bit;do bash "$B/$k.sh" "$out";done
python3 "$B/regression.py" "$out"
python3 "$B/witness.py" "$out" "$out/dev"
python3 "$B/reveal.py" "$out" "$out/dev"
python3 "$B/one_bit.py" "$out" "$out/dev"
python3 "$B/exceptions.py" "$out" "$out/dev"
match_cost_data dev/exceptions.json
python3 "$B/plot.py" "$out/dev"
match_cost_data dev/timing.svg
for p in example.json bit.json prefixes.txt heights.csv routes.gz;do match_cost_data "dev/$p";done
echo 'Checked the fixed-placement counterexample and information tradeoff.'
if [[ $mode == theory ]];then exit 0;fi
bash "$B/ledger.sh" "$out"
cp "$B/blind/draw.json" "$out/blind/"
if [[ $mode == --generate ]];then
    python3 "$B/experiment.py" repeat "$out" "$out/blind"
    python3 - "$out/blind" "$B/blind" <<'PY'
import gzip,json,sys
from pathlib import Path
def normalize(file):
    rows=[json.loads(r) for r in gzip.decompress(file.read_bytes()).splitlines()]
    for r in rows:
        if isinstance(r,dict):r.pop('wall_us',None)
    return rows
for f in Path(sys.argv[2]).glob('[0-9]*.gz'):
    assert normalize(f)==normalize(Path(sys.argv[1])/f.name),f
PY
else
    cp "$B"/blind/[0-9]*.gz "$out/blind/"
fi
for part in blind dev;do
    if [[ $part == blind ]];then
        src="$out/blind"
        python3 "$B/compare.py" "$src" "$out" "$src"
        for p in games.csv summary.json;do match_cost_data "blind/$p";done
    else
        src=research/delay/blind
        python3 "$B/compare.py" "$src" "$out" "$out/dev" dev
    fi
    for p in decision.json picks.csv;do match_cost_data "$part/$p";done
    python3 "$B/atlas.py" "$src" "$out" "$out/$part"
    for p in atlas.gz values.csv rates.json;do match_cost_data "$part/$p";done
    python3 "$B/conversion.py" "$src" "$out/$part"
    match_cost_data "$part/conversion.csv"
    python3 "$B/routes.py" "$src" "$out" "$out/$part"
    match_cost_data "$part/pick_paths.gz"
    python3 "$B/ledger.py" "$src" "$out" "$out/$part"
    python3 "$B/balance.py" "$out/$part"
    for p in ledger.csv balance.json;do match_cost_data "$part/$p";done
    echo "Checked all $part results."
done
