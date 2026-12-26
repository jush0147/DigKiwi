#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
python3 restore.py "$@"
cd target/ref/research
for d in double_return second_hole; do
    (
        cd "$d"
        export CARGO_TARGET_DIR="$PWD/target"
        cargo build --locked --release
        python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
        target/release/variants <target/roots >target/options
        if [[ $d == double_return ]]; then
            time bash batch.sh target/roots lazy >target/full
            python3 score.py target/full target/points.csv
            cp target/points.csv points.csv
        else
            python3 select.py
            python3 probe.py
            time bash batch.sh target/roots lazy >target/main
            time bash batch.sh target/short lazy >target/alt
        fi
    )
done
