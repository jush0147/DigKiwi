#!/bin/bash
# Run in research/slot_certificates. Add "full" to redo eager timing checks
# and the complete native command closure for all three selected cases.
set -euo pipefail
mkdir -p target
cargo build --locked --release
cargo build --locked --release --manifest-path ../prep_timing/Cargo.toml --bin replay --bin timing --target-dir target/reference
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/both
xz -dc ../prep_timing/{dev,solutions}.xz >target/prior
for mode in lazy drop free; do
    time target/release/slot-certificates "$mode" <target/both >"target/$mode"
done
if [[ ${1:-} == full ]];then
    time target/release/slot-certificates eager <target/both >target/eager
    python3 compare.py >target/comparison.txt
    cmp comparison.txt target/comparison.txt
    cmp comparison.csv target/comparison.csv
else
    python3 compare.py --partial >target/quick.txt
    diff <(cut -d, -f1-13 comparison.csv) <(cut -d, -f1-13 target/comparison.csv)
fi
cat five.in complement.in greedy.in >target/roots3
xz -dc five.xz complement.xz greedy.xz >target/r3
xz -dc complement.xz >target/comp
xz -dc greedy.xz >target/greedy
sed -n '1127p' target/both | cmp - greedy.in
cat five.in complement.in | python3 prefix.py >target/words
cmp prefix.jsonl target/words
target/release/prefix <target/words | cmp - prefix.txt
target/release/slot-certificates lazy <target/roots3 >target/new3
target/reference/release/timing <target/roots3 >target/relative
cmp target/relative target/r3
if [[ ${1:-} == full ]];then
    target/reference/release/timing native <target/roots3 >target/native
    cmp target/native target/r3
fi
paste target/roots3 target/r3 | target/reference/release/replay | cmp - replays.txt
for f in five complement;do
    xz -dc "$f.xz" >target/one
    python3 certificate.py "$f.in" target/one | cmp - "$f.txt"
done
python3 - <<'PY'
from value import *
for a,v in looper('target/r3','target/new3'):
    assert normalized(a)==v['table']
PY
python3 synergy.py | cmp - synergy.txt
python3 allocation.py | cmp - allocation.txt
echo 'All selected comparisons passed'
