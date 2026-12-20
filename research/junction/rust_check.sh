#!/usr/bin/env bash
# Optional. Extract the pinned reference into scratch, never edit its branch.
set -euo pipefail
cd "$(dirname "$0")"
out=$(mktemp -d)
echo "Using $out"
git -C ../.. archive 5e8ee951bf40ec64e325fde8fa271b26c869b949 \
  block-stacker support research/cheese_extremum | tar -x -C "$out"
dir="$out/research/cheese_extremum"
# Accept sonic drop and assert this trace's measured height, not best100's.
sed -i '/"Right" => s.move_horizontal(1),/a\                "SD" => s.sonic_drop(),
s/assert!(peak <= 3);/assert_eq!(peak, 4);/' "$dir/check.rs"
cargo run --quiet --release --locked --manifest-path "$dir/Cargo.toml" -- "$PWD/data/example.jsonl"
