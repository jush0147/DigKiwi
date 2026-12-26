#!/usr/bin/env bash
set -euo pipefail
out=$(mkdir -p "${1:?fresh build directory}" && cd "$1" && pwd)
Y=research/option_value
tmp=$(mktemp -d "$out/force-XXXXXX")
sed "s|../../block|$PWD/block|g;s/option-host/forced-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/forced-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
sed 's/let keys: Vec<Input>/let keys: Vec<Vec<Input>>/;s/\&\[keys\], 240/\&keys, t+25/' research/equal_time/reroute.rs >> "$tmp/host.rs"
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$CARGO_TARGET_DIR/release/forced-host" "$out/"
