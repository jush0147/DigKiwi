#!/usr/bin/env bash
set -euo pipefail
out=${1:?output directory}
mkdir -p "$out"
g++ -std=c++20 -O3 -march=native -Wall -Wextra research/stop_search/prove.cpp -o "$out/solve"
CARGO_TARGET_DIR="$out/build" RUSTFLAGS='-C target-cpu=native' cargo build --release --locked -p blockfish --features strata-study,block-stacker --bin digkiwi-play
