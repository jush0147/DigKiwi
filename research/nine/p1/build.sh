#!/usr/bin/env bash
set -eu
export RUSTFLAGS='-C target-cpu=x86-64-v3'
export CARGO_TARGET_DIR="$(realpath -m "$1")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 research/nine/p1/instrument.py "$tmp/probe"
cd "$tmp/probe"
cargo build -j1 --offline --locked --release -p blockfish --features block-stacker,zero-profile --example astra_9l
cp "$CARGO_TARGET_DIR/release/examples/astra_9l" "$CARGO_TARGET_DIR/release/examples/p1_trace"
