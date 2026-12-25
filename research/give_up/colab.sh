#!/usr/bin/env bash
# colab.sh OUT [GAMES]   The 3,000 test games of PLAN.md on one machine with any number of cores.
# Parts of ten games; a part that is already in OUT is not played again. Run it from a checkout of the seeds' commit.
set -euo pipefail
OUT=$1; GAMES=${2:-3000}; mkdir -p "$OUT"
cargo build --locked --release -p blockfish --features convert-study,block-stacker --example give_up 2>&1 | tail -1
export OUT BIN=${CARGO_TARGET_DIR:-$PWD/target}/release/examples/give_up
part() {
    local f; f=$(printf '%s/part-%04d.csv' "$OUT" "$1"); [ -s "$f" ] && return 0
    "$BIN" "$1" 10 1 159 161 167 170 172 175 < research/give_up/test-seeds.txt > "$f.tmp" && [ "$(wc -l < "$f.tmp")" = 10 ] && mv "$f.tmp" "$f"
}
export -f part
echo "$(nproc) cores, $(ls "$OUT" | grep -c 'csv$' || true) parts already there"
seq 0 10 $((GAMES - 1)) | xargs -P "$(nproc)" -I X bash -c 'part X'
