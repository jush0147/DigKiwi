#!/bin/bash
# Run at repository root. Leave tracked sources (including the driver) untouched.
set -euo pipefail
out=$(realpath "$1")
mkdir -p "$out"
w=$(mktemp -d "$out/build-XXXXXX")
cp -r block-stacker blockfish-engine blockfish-client support Cargo.toml Cargo.lock "$w/"
ln -s "$PWD/research" "$PWD/models" "$w/"
# Change only the input to the separate cheese PRNG in the disposable copy.
python3 - "$w/block-stacker/src/stacker.rs" <<'PY'
from pathlib import Path
import sys
file=Path(sys.argv[1])
data=file.read_text()
key="random::prng_from_seed(rng_seed ^ 0x9E3779B97F4A7C15)"
assert data.count(key)==1
file.write_text(data.replace(key,'random::prng_from_seed(std::env::var("SECOND_STREAM").unwrap().parse::<u64>().unwrap() ^ 0x9E3779B97F4A7C15)'))
PY
export RUSTFLAGS="-C target-cpu=native" CARGO_TARGET_DIR="$out/target"
cargo build --locked --release --manifest-path "$w/Cargo.toml" -p blockfish --features strata-study,block-stacker --bin digkiwi-play
cp "$out/target/release/digkiwi-play" "$out/cross"
