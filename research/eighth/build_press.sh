#!/usr/bin/env bash
set -euo pipefail
Y=research/option_value
out=$(cd "${1:?existing study build}" && pwd)
tmp=$(mktemp -d)
sed "s|../../block|$PWD/block|g;s/option-host/press-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
sed 's/option-host/press-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
sed '/assert_eq!(\&route/r research/eighth/append.rs' "$Y/follow.rs" >> "$tmp/host.rs"
grep -q 'let revealed' "$tmp/host.rs"
export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="$out/build"
cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
cp "$out/build/release/press-host" "$out/"
