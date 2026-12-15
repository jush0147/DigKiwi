#!/bin/bash
# Use the existing six-file J1 test. The game source comes from the trace header.
set -euo pipefail
data=$(realpath "$1")
export J1_DIR=$(mktemp -d)
trap 'rm -r "$J1_DIR"' EXIT
for i in 0 1; do
    ln -s "$data/margin$i.gz" "$J1_DIR/161-$i-u.gz"
    ln -s "$data/pair$i.gz" "$J1_DIR/161-$i-j.gz"
done
ln -s "$data/u.gz" "$J1_DIR/full-0-j.gz"
ln -s "$data/m.gz" "$J1_DIR/full-1-j.gz"
if [[ $# == 2 ]]; then
    "$2" replay_joint --ignored --nocapture
else
    cargo test --release --locked --offline -p blockfish --features block-stacker,zero-profile,ordered-bc4 --bin digkiwi-hunt replay_joint -- --ignored --nocapture
fi
