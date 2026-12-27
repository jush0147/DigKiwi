#!/usr/bin/env bash
set -euo pipefail
b=${1:?use a fresh output directory}
mode=${2:-audit}
k=research/shape_credit
[[ ! -e "$b" ]]
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
case "$mode" in audit) task=audit;; games) task=repeat;; *) exit 2;;esac
python3 -c 'assert __debug__'
bash "$k/build.sh" "$b" "$mode"
bash research/delay/build.sh "$b/reg"
python3 research/deadline_cost/regression.py "$b/reg"
python3 -u "$k/shape_test.py" "$task" "$b" "$k/blind" "$b/blind"
bash "$k/extra.sh" "$b"
python3 "$k/verify3.py" "$b" "$k/blind" "$b/extra"
python3 "$k/illustrate.py" "$b" "$b/extra"
python3 - "$k" "$b" <<'PY'
from pathlib import Path
import csv,gzip,sys
src,dst=map(Path,sys.argv[1:])
for p in ('blind','extra'):
    for f in (src/p).rglob('*'):
        if not f.is_file() or f.name=='draw.json' or f.name.endswith('.jsonl.gz'):continue
        def read(path):
            if path.suffix=='.gz':return gzip.decompress(path.read_bytes())
            if path.name=='timing.csv':return [(r['i'],r['t'],r['n'])for r in csv.DictReader(path.open())]
            return path.read_bytes()
        assert read(f)==read(dst/f.relative_to(src)),f
print('Reproduced matching, geometry checks, keys and outcomes.')
PY
