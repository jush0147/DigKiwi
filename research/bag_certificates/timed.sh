#!/usr/bin/env bash
set -euo pipefail
python3 make.py
cargo build --release --locked --bin timed
mapfile -t files < <(grep -v '^#' ../inc_fast_srs/blind_seeds_128.txt | sed 's|^|target/traces/|;s|$|.jsonl|')
target/release/timed "${files[@]}" >target/timed.csv
