#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
g++ -std=c++20 -O3 -Wall -Wextra -march=native -Iresearch/stop_search -I"$out" research/delay/action.cpp -o "$out/action"
if [[ ${2:-} == host ]]; then
    Y=research/option_value
    out=$(cd "$out" && pwd)
    tmp=$(mktemp -d "$out/delay-XXXXXX")
    sed "s|../../block|$PWD/block|g;s/option-host/delay-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
    sed 's/option-host/delay-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
    sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
    cat research/delay/host.rs >> "$tmp/host.rs"
    export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
    cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
    cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
    cp "$CARGO_TARGET_DIR/release/"{digkiwi-play,delay-host} "$out/"
fi
