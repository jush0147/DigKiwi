#!/bin/bash
# A separate post-hoc check. Preserve the original frozen replay test.
set -euo pipefail
python3 fork.py >target/fork.txt
paste target/split.jsonl target/split.out | target/release/verify >>target/fork.txt
cargo build --release --locked --bin fork
target/release/fork <target/fork.jsonl >>target/fork.txt
