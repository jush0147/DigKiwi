#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/target/ref/research/double_return"
python3 variants.py select
time bash batch.sh target/alt lazy >target/alt.full
time bash batch.sh target/alt free >target/alt.free
python3 variants.py run >variants.txt
cp target/alternatives.csv alternatives.csv
python3 reveal.py >reveal.txt
for mode in drop free; do
    time bash batch.sh target/roots "$mode" >"target/$mode"
done
python3 - <<'PY'
from audit import *
out=[]
for i,(a,z,l,u,row) in enumerate(zip_longest(read('roots'),read('full'),read('drop'),read('free'),csv.DictReader(open('points.csv')))):
    assert keys(l)<=keys(z)<=keys(u)
    lower,upper=get(a,l),get(a,u)
    assert all(lower[k]<=int(row[k])<=upper[k] for k in policies+extra)
    out.append(dict(idx=i,**{'lo_'+k:lower[k] for k in policies+extra},**{'hi_'+k:upper[k] for k in policies+extra}))
with open('bounds.csv','w') as f:dump(f,out)
PY
python3 summarize.py >summary.txt
