#!/bin/sh
# Linux host, repository root or any current directory. No network game access.
set -eu
cd "$(dirname "$0")/.."
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$PWD/target}"
export J1_DIR="$PWD/research/astra_joint/data"
bin="$CARGO_TARGET_DIR/release"
cargo test --release --locked -p block-stacker
cargo test --release --locked -p blockfish --features decision,block-stacker
cargo build --release --locked -p blockfish --features decision,block-stacker \
    --bin digkiwi --bin digkiwi-replay --bin digkiwi-play --bin digkiwi-decide
python3 -B research/release_02/regression.py "$bin"

cargo test --release --locked -p blockfish --features split-study \
    --lib --bin digkiwi-hunt --example bounded --example split_study -- --include-ignored
cargo build --release --locked -p blockfish --features flux --bin digkiwi-hunt
python3 -B research/flux/recheck.py research/neon_baseline/results \
    "$bin/digkiwi-hunt" 15818451016100473251
python3 -B research/flux/verify.py research/flux/evidence/study.zip
python3 -B research/bounded/test_budget.py

work=$(mktemp -d)
echo "Recomputed tables are in $work"
python3 -B research/neon_baseline/verify.py research/neon_baseline/results/corrected.zip "$work/neon"
cmp "$work/neon/paired.csv" research/neon_baseline/results/paired.csv
cmp "$work/neon/summary.json" research/neon_baseline/results/summary.json
python3 -B research/release_02/analyze.py research/release_02/results "$work/release"
for name in hashes.json paired.csv summary.json; do
    cmp "$work/release/$name" "research/release_02/results/$name"
done
