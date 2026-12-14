#!/bin/bash
set -euo pipefail
deps=target/visible100/release/deps
# Use the exact rlib compiled into the paired executable. Require a unique build.
mapfile -t files < <(grep -l 'ai/ordered.rs' "$deps"/blockfish-*.d)
test "${#files[@]}" -eq 1
stem=$(basename "${files[0]}" .d)
rustc --edition 2018 -C opt-level=3 -C target-cpu=x86-64-v3 -L "dependency=$deps" \
    --extern "blockfish=$deps/lib$stem.rlib" research/sol_ordered/kernel.rs -o target/ordered-kernel
