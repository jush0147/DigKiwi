#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 restore.py original-bfs
(
    cd target/ref/research/second_hole
    export CARGO_TARGET_DIR="$PWD/target"
    cargo build --locked --release
    python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
)
python3 witness.py >target/check350
cmp case350.txt target/check350
cat target/check350
