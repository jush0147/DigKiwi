#!/bin/bash
set -euo pipefail
cargo build --release --locked
python3 menus.py >target/menus.txt
for f in menus.txt dev.menus.csv trial.menus.csv;do cmp "$f" "target/$f";done
python3 prefix.py >target/prefix.json
cmp prefix.json target/prefix.json
target/release/prefix >target/prefix.txt
cmp prefix.txt target/prefix.txt
python3 stress.py >target/stress.txt
cmp stress.txt target/stress.txt
for mode in relative native;do
    target/release/timing "$mode" <stress.in >"target/full-$mode"
    cmp stress.out "target/full-$mode"
done
paste stress.in stress.out | target/release/replay >target/stress.checks
cmp stress.checks target/stress.checks
echo "post hoc checks passed"
