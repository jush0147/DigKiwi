#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
export CARGO_TARGET_DIR="$PWD/target"
cargo build --release --locked --manifest-path ../second_hole/Cargo.toml
cargo build --release --locked
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
python3 prefix.py >target/prefix
target/release/window-code <target/prefix >target/start
cmp start.txt target/start
python3 pairs.py >target/confirm
cmp confirm.txt target/confirm
cmp target/edges edges.txt
cmp target/upper <(xz -dc upper.xz)
cmp target/replay <(xz -dc replay.xz)
python3 seven.py >target/seven
cmp seven.txt target/seven
cmp target/replay <(xz -dc seven.xz)
echo 'The 4,005 pairs and the seven positions passed.'
python3 evaluate.py >target/rows
cmp target/rows <(xz -dc scores.xz)
python3 capacity.py >target/cap
cmp capacity.txt target/cap
cmp menus.txt target/menus
cmp packing.json target/packing
python3 static.py >target/fixed
cmp static.txt target/fixed
cmp functions.txt target/functions
python3 extra.py >target/add
cmp extra.jsonl target/add
python3 codebook.py >target/codebook
cmp codebook.txt target/codebook
echo 'All local capacities and the 198,135 pairs passed.'
if [[ ${1:-} == full ]]; then
    python3 reference.py >target/independent
    cmp reference.txt target/independent
    python3 batch.py >target/rescan
    echo 'The selected old roots also reproduced from positions.'
fi
