#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
cargo build --release --target-dir target --locked
python3 roots.py >target/roots
python3 neighbours.py >target/near
bash batch.sh near sweep
python3 neighbours.py target/sweep >target/variants
python3 last_two.py >target/pairs
bash batch.sh pairs two
python3 last_two.py target/two >target/two-hits
python3 sweep.py >target/three
bash batch.sh three third
python3 sweep.py target/third >target/mixed
python3 only_y.py >target/ys
python3 screen.py >target/pool
bash batch.sh pool broad
python3 only_y.py --pool >target/larger
for f in variants two-hits mixed ys pool larger; do
    cmp "target/$f" "evidence/discovery/$f"
done
echo 'Search histories checked.'
