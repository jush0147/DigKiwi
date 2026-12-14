#!/bin/bash
set -eu
cargo build --release --locked --offline -p blockfish --features block-stacker,research-profile --example sol_budget_cut --example sol_root_replay
