#!/bin/bash
set -eu
cargo build --release --offline --locked -p blockfish --features block-stacker --example sol_reveal
