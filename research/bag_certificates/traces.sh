#!/usr/bin/env bash
set -euo pipefail
mkdir -p target/traces
cargo build --locked --release --manifest-path ../../Cargo.toml -p blockfish --features convert-study,block-stacker --bin digkiwi-play --target-dir target
grep -v '^#' ../inc_fast_srs/blind_seeds_128.txt | xargs -P4 -I {} bash -c '
target/release/digkiwi-play --seed "$1" --strategy wide_v2 --trace >"target/traces/$1.jsonl"' _ {}
