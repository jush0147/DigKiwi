#!/bin/bash
# build.ps1 for Linux on X11. Needs Rust, Node.js, Google Chrome and the X11 headers
# (Debian and Ubuntu: libx11-dev libxext-dev).
set -euo pipefail
cd "$(dirname "$0")/.."
cargo build --locked --release -p blockfish --features convert-study,block-stacker --bins
rustc --edition 2021 -O deploy/sampler-x11.rs -o target/release/digkiwi-sample
cargo test --locked --release -p blockfish --features convert-study,block-stacker --lib --test pivotal --test convert
npm --prefix deploy ci --ignore-scripts --no-audit --no-fund
node --test deploy/*.test.mjs
node deploy/audit.mjs
