#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
bash build.sh
python3 origins.py >target/origin
cmp origin.json target/origin
python3 upper.py >target/upper
cmp upper.txt target/upper
cmp six.jsonl target/six
python3 certify.py >target/cert
cmp cert.txt target/cert
cmp target/routes <(xz -dc routes.xz)
target/release/sharp-bound <target/routes >target/full
cmp replay.txt target/full
python3 signals.py >target/signals
cmp signals.txt target/signals
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
python3 guards.py >target/guards
cmp guards.txt target/guards
echo 'Both constructions, all replays, information sets and guarantee checks passed.'
