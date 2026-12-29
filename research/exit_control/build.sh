#!/usr/bin/env bash
set -euo pipefail
mkdir -p "${1:?build directory}"
out=$(cd "$1" && pwd)
Y=research/option_value
tmp=$(mktemp -d "$out/exit-XXXXXX")
sed "s|../../block|$PWD/block|g;s/option-host/exit-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/exit-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
cat research/exit_control/host.rs >> "$tmp/host.rs"
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$CARGO_TARGET_DIR/release/exit-host" "$out/"
cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
cp "$CARGO_TARGET_DIR/release/digkiwi-play" "$out/"
