#!/usr/bin/env bash
set -euo pipefail
K=research/fast_release
b=${1:?use a fresh output directory}
mode=${2:-audit}
[[ ! -e "$b" ]]
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'assert __debug__'
case "$mode" in games) task=repeat;; audit) task=audit;; *) exit 2;;esac
bash "$K/build.sh" "$b" "$mode"
bash research/delay/build.sh "$b/reg"
python3 research/deadline_cost/regression.py "$b/reg"
python3 -u "$K/registered.py" "$task" "$b" "$K/blind" "$b/blind"
python3 - "$K/blind" "$b/blind" <<'PY'
import json,csv,sys,gzip
from pathlib import Path
s,d=map(Path,sys.argv[1:])
for f in s.rglob('*'):
    if not f.is_file() or f.name=='draw.json' or f.name.endswith('jsonl.gz'):continue
    out=d/f.relative_to(s)
    def read(f):
        if f.suffix=='.gz':return gzip.decompress(f.read_bytes())
        if f.name=='report.json':
            r=json.loads(f.read_bytes())
            del r['timings'],r['ratio']
            return r
        if f.name in ('builds.csv','probes.csv'):
            return [{k:v for k,v in row.items()if not k.endswith('_us')}for row in csv.DictReader(f.open())]
        return f.read_bytes()
    assert read(f)==read(out),f
print('Matched reference, certificates, policy books, forks and paired outcomes.')
PY
