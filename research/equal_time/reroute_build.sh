#!/usr/bin/env bash
set -euo pipefail
out=$(mkdir -p "${1:?fresh build directory}" && cd "$1" && pwd)
Y=research/option_value
bash research/equal_time/single_build.sh "$out"
tmp=$(mktemp -d "$out/reroute-XXXXXX")
sed "s|../../block|$PWD/block|g;s/option-host/reroute-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/reroute-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
cat research/equal_time/reroute.rs >> "$tmp/host.rs"
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$CARGO_TARGET_DIR/release/"{digkiwi-play,reroute-host} "$out/"
