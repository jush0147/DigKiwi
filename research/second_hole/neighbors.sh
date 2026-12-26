#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 near.py generate >target/near
python3 near.py two >target/two
bash batch.sh target/near lazy >target/nres
python3 near.py evaluate >target/near.txt
cmp near.txt target/near.txt
bash batch.sh target/two lazy >target/twores
python3 near.py evaluate two twores >target/two.txt
cmp two.txt target/two.txt
echo 'All neighborhood checks passed.'
