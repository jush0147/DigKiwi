#!/bin/bash
set -euo pipefail
w=$(realpath "$1")
mkdir -p "$w/a" "$w/n"
files=(Cargo.toml Cargo.lock blockfish.proto blockfish-client blockfish-engine support block-stacker)
git -C ../.. archive 19a868bfb4225fe4b7a04bf3498a43441ad91cbb "${files[@]}" research/nine/nine.json research/nine/p1 |tar -xC "$w/a"
git -C ../.. archive 082eacb777798609345c65c225ea1030fdbd1e2e "${files[@]}" |tar -xC "$w/n"
(cd "$w/a"; bash research/nine/p1/cross/build.sh "$w/trace" --rank)
(cd "$w/n"; cargo build -j2 --offline --locked --release -p blockfish --features block-stacker --example wp_p1_contract_audit)
