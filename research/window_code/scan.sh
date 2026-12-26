#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
export CARGO_TARGET_DIR="$PWD/target"
cargo build --release --locked --manifest-path ../second_hole/Cargo.toml
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/scan-roots
mv target/scan-roots target/roots
g++ -O3 -std=c++20 -march=native direct.cpp -o target/direct
python3 generate.py 80000 >target/in
split -n l/4 -d target/in target/in.
printf '%s\n' target/in.[0-9][0-9] | xargs -P4 -I{} bash -c 'target/direct <"$1" >"$1.out"' _ {}
cat target/in.[0-9][0-9].out >target/direct.out
python3 pairs.py search >target/selected
cmp pairs.txt target/selected
echo 'Reproduced selection of the 54 contexts.'
if [[ ${1:-} == larger ]]; then
    python3 larger.py inputs >target/bulk
    split -n l/4 -d target/bulk target/bulk.
    printf '%s\n' target/bulk.[0-9][0-9] | xargs -P4 -I{} bash -c 'target/direct <"$1" >"$1.out"' _ {}
    cat target/bulk.[0-9][0-9].out >target/bulk.out
    python3 larger.py >target/large
    cmp larger.txt target/large
    echo 'Reproduced the exploratory screen for larger obstructions.'
fi
