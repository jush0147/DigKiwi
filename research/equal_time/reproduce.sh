#!/usr/bin/env bash
set -euo pipefail
D=research/equal_time
V=${1:?provide a fresh build directory}
mkdir -p "$V/check"
bash "$D/build.sh" "$V"
python3 "$D/test_measure.py"
src="$D/results"
if [[ ${2:-} == --generate ]]; then
    bash "$D/build_host.sh" "$V"
    src="$V/generated"
    mkdir -p "$src"
    cp "$D/results/draw.json" "$src/"
    python3 "$D/crossed.py" run "$V" "$src" "$D/results"
    for f in "$D"/results/*.json.gz; do
        cmp <(gzip -cd "$f") <(gzip -cd "$src/${f##*/}")
    done
fi
python3 "$D/audit.py" "$src" "$V" "$V/check"
python3 "$D/measure.py" "$src" "$V/check"
python3 "$D/selection.py" "$V/check" "$V/check"
python3 "$D/shape_trace.py" "$src" "$V/check"
if [[ -e $D/results/summary.json ]]; then
    for p in "$V"/check/*; do cmp "$p" "$D/results/${p##*/}"; done
fi
