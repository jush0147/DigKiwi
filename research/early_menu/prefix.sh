#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/target/ref/research/double_return"
for model in raw prefix; do
    bash batch.sh target/roots "$model" >"target/$model"
    python3 - "$model" <<'PY'
from audit import *
count=0
for a,b in zip_longest(read('full'),read(sys.argv[1])):
    assert a['id']==b['id'] and a['table']==b['table']
    count+=1
print(sys.argv[1],count,'tables equal')
PY
done
