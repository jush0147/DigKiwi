#!/bin/bash
set -eu
export RUSTFLAGS='-C target-cpu=x86-64-v3'
export CARGO_TARGET_DIR="$PWD/target/visible100"
cargo build --offline --release --locked -p blockfish --features block-stacker,research-profile,ordered-bc4 --example sol_ordered
