#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?existing build directory}" && pwd)
Y=research/option_value
tmp=$(mktemp -d "$out/src-XXXXXX")
sed "s|../../block|$PWD/block|g;s/option-host/equal-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/equal-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
cat research/equal_time/host.rs >> "$tmp/host.rs"
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$CARGO_TARGET_DIR/release/equal-host" "$out/"
