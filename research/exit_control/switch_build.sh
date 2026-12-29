#!/usr/bin/env bash
set -euo pipefail
mkdir -p "${1:?build directory}"
out=$(cd "$1" && pwd)
Y=research/option_value
tmp=$(mktemp -d "$out/switch-XXXXXX")
sed "s|../../block|$PWD/block|g;s/option-host/switch-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/switch-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
cat research/exit_control/switch_host.rs > "$tmp/host.rs"
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$CARGO_TARGET_DIR/release/switch-host" "$out/"
