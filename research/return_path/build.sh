#!/usr/bin/env bash
set -euo pipefail
mkdir -p "${1:?output}"
out=$(cd "$1" && pwd)
Y=research/option_value
tmp=$(mktemp -d "$out/return-XXXXXX")
sed "s|../../block|$PWD/block|g;s/option-host/return-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/return-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
sed '/^fn play(/,$d' "$Y/host.rs" > "$tmp/host.rs"
cat research/return_path/verify.rs >> "$tmp/host.rs"
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$CARGO_TARGET_DIR/release/return-host" "$out/"
bash research/exit_control/switch_build.sh "$out"
cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
cp "$CARGO_TARGET_DIR/release/digkiwi-play" "$out/"
