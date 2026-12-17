#!/usr/bin/env bash
# Run from repository root. Use a fresh output directory.
set -eu
a=research/nine/geometry/deploy
source "$a/env.sh"
echo 'd99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412  models/spatial_bc4.txt' | sha256sum -c -
opts=(--release --locked --offline -j2 -p blockfish --features block-stacker,zero-profile)
cargo test "${opts[@]}" --lib boundary_checks
cargo test "${opts[@]}" --bin digkiwi-hunt -- --nocapture
cargo build "${opts[@]}" --bin digkiwi-hunt
python3 -B "$a/experiment.py" "${1:?supply a new results directory}" "$CARGO_TARGET_DIR/release/digkiwi-hunt"
python3 -B "$a/tail.py" "$1"
