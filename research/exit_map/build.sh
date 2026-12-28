#!/usr/bin/env bash
# Rebuild the two unchanged historical offline binaries from this checkout.
set -euo pipefail
mkdir -p "$1"
out=$(cd "$1" && pwd)
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="$out/target"
cargo build --release --locked -p blockfish --features strata-study,block-stacker --bin digkiwi-play
cp "$CARGO_TARGET_DIR/release/digkiwi-play" "$out/"
tmp=$(mktemp -d "$out/host-XXXXXX")
Y=research/option_value
sed "s|../../block|$PWD/block|g;s/option-host/nine-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/nine-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
cat research/fast_release/host.rs >> "$tmp/host.rs"
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$CARGO_TARGET_DIR/release/nine-host" "$out/"
