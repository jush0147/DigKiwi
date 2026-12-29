#!/bin/bash
set -eu
b=$(mkdir -p "$1" && cd "$1" && pwd)
Y=research/option_value
k=research/visible_cost
export RUSTFLAGS="-C target-cpu=native" CARGO_TARGET_DIR="$b/build"
bash research/equal_time/reroute_build.sh "$b"
d=$(mktemp -d "$b/offers-XXXXXX")
sed "s|../../block|$PWD/block|g;s/option-host/offer-host/g" "$Y/Cargo.toml" > "$d/Cargo.toml"
sed 's/option-host/offer-host/g' "$Y/Cargo.lock" > "$d/Cargo.lock"
cp "$k/offers.rs" "$d/host.rs"
cargo build --locked --release --manifest-path "$d/Cargo.toml"
cp "$b/build/release/offer-host" "$b/"
(cd "$k";g++ -O3 -std=c++20 -Wall -Wextra -march=native price.cpp -o "$b/price")
