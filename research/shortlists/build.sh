#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search research/shortlists/cover.cpp -o "$out/cover"
if [[ ${2:-} == host ]]; then
    export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="$(cd "$out" && pwd)/build"
    cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
    cp "$CARGO_TARGET_DIR/release/digkiwi-play" "$out/"
fi
sed '/^int need\[/,$d' research/frontier5/outer.cpp > "$out/art.h"
sed '/^int main(/,$d' research/rejoin/art.cpp > "$out/art_impl.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/rejoin research/shortlists/outer.cpp -o "$out/outer"
