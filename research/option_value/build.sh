#!/usr/bin/env bash
set -euo pipefail
out=${1:?provide a clean build directory}
out=$(mkdir -p "$out" && cd "$out" && pwd)
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="$out/build"
cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
cargo build --locked --release --manifest-path research/option_value/Cargo.toml
cp "$out/build/release/"{option-host,digkiwi-play} "$out/"
python3 -c 'import sys;sys.path.insert(0,"research/option_value"); import panel;panel.compile_table(panel.Path(sys.argv[1]))' "$out"
