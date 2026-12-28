#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
export PYTHONDONTWRITEBYTECODE=1
python3 -c "import sys; sys.exit(not __debug__)"
python3 dictionary.py >target/ylog &
dictionary=$!
CARGO_TARGET_DIR="$PWD/target" cargo build --manifest-path ../one_spare/Cargo.toml \
    --release --locked --bin verify --bin witness --bin native
python3 direct.py >target/direct &
native=$!
python3 obstructions.py >target/nonfaces
python3 dual.py >target/dual
python3 eight.py >target/eight
python3 joint.py >target/greedy
for name in design lower; do
    g++ -O3 -Wall -Wextra -std=c++20 "$name.cpp" -o "target/$name"
done
target/lower 16 4 25 <target/faces >target/cuts16
target/lower 12 6 25 <target/faces >target/cuts12
python3 cuts.py >target/verified
target/design 16 0 2 51 9 <target/faces >target/plan16
target/design 12 41 1 0 13 <target/faces >target/plan12
python3 replay_cells.py >target/replay
python3 branch.py >target/branch
wait "$dictionary"
wait "$native"
python3 audit.py >target/audit
for name in blockers branch_scripts scripts cuts16 cuts12; do
    xz -dc "evidence/$name.xz" | cmp - "target/$name"
done
for name in dual branch nonfaces replay greedy verified plan12 plan16 ylog ytables eight direct audit prefix; do
    cmp "evidence/$name" "target/$name"
done
echo 'All obstructions, controls, tables, lower certificates, path values and replays match.'
if [[ ${1:-} == deep ]]; then
    CARGO_TARGET_DIR="$PWD/target" cargo build --manifest-path ../one_spare/Cargo.toml \
        --release --locked --bin one-spare
    python3 ../one_spare/inputs.py >target/input
    split -d -n l/3 target/input target/chunk
    jobs=()
    for i in 00 01 02; do
        target/release/one-spare audit <"target/chunk$i" >"target/res$i" &
        jobs+=("$!")
    done
    for pid in "${jobs[@]}"; do wait "$pid"; done
    cat target/res00 target/res01 target/res02 >target/paths
    python3 ../one_spare/score.py >target/report
    python3 ../one_spare/menus.py >target/counts
    for name in input paths menus; do
        xz -dc "../one_spare/evidence/$name.xz" | cmp - "target/$name"
    done
    for name in values.csv report counts; do
        cmp "../one_spare/evidence/$name" "target/$name"
    done
    echo 'The baseline input, audited moves, values and maximal families also match.'
fi
