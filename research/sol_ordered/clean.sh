#!/bin/bash
# Build the pre-experiment library plus just the new example harness.
set -euo pipefail
root=$PWD
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git archive 6f6934e Cargo.toml Cargo.lock blockfish-engine blockfish-client block-stacker support blockfish.proto | tar x -C "$work"
cp blockfish-engine/examples/sol_ordered.rs "$work/blockfish-engine/examples/"
export RUSTFLAGS='-C target-cpu=x86-64-v3'
export CARGO_TARGET_DIR="$root/target/sol-ordered-clean"
(cd "$work" && cargo build --offline --release --locked -p blockfish --features block-stacker,research-profile --example sol_ordered)
cp "$CARGO_TARGET_DIR/release/examples/sol_ordered" "$root/target/visible100/release/examples/sol_ordered_clean"
