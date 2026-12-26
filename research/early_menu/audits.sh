#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/target/ref/research"
(
    cd slot_certificates
    export CARGO_TARGET_DIR="$PWD/target"
    cargo build --locked --release
    cp ../double_return/target/roots target/both
    xz -dc ../prep_timing/{dev,solutions}.xz >target/prior
    for mode in lazy drop free; do
        time target/release/slot-certificates "$mode" <target/both >"target/$mode"
    done
    python3 compare.py --partial >target/quick.txt
    diff -u <(cut -d, -f1-13 comparison.csv) <(cut -d, -f1-13 target/comparison.csv) >target/slot.diff || [[ $? == 1 ]]
)
(
    cd window_code
    ln -sfn ../../second_hole/target/release target/release
    cp ../second_hole/target/roots target/roots
    python3 pairs.py >target/confirm
    cmp target/confirm confirm.txt
    cmp target/edges edges.txt
    cmp target/upper <(xz -dc upper.xz)
    cmp target/replay <(xz -dc replay.xz)
    python3 seven.py >target/seven
    cmp seven.txt target/seven
    cmp target/replay <(xz -dc seven.xz)
    python3 extra.py >target/add
    cmp target/add extra.jsonl
)
