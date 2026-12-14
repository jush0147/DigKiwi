#!/bin/bash
set -euo pipefail
root=$PWD
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git archive 8f18878 Cargo.toml Cargo.lock blockfish-engine blockfish-client block-stacker support blockfish.proto | tar x -C "$work"
python3 research/sol_ordered/insert.py "$work"
export RUSTFLAGS='-C target-cpu=x86-64-v3'
export CARGO_TARGET_DIR="$root/target/sol-ordered-clean"
(cd "$work" && cargo build --offline --release --locked -p blockfish --features block-stacker,research-profile,ordered-bc4 --example sol_ordered)
cp "$CARGO_TARGET_DIR/release/examples/sol_ordered" "$root/target/visible100/release/examples/sol_ordered_cells"
