#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export CARGO_TARGET_DIR="$PWD/target"
cargo build --locked --release --manifest-path ../second_hole/Cargo.toml
cargo build --locked --release
