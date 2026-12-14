#!/usr/bin/env bash
set -euo pipefail
d=research/nine/p1/cross
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
mkdir "$w/n" "$w/s"
git archive 127774994b92e74cb13a6cf46e7187d7dbddc7d3 Cargo.lock Cargo.toml blockfish-engine block-stacker blockfish-client support blockfish.proto |tar -xC "$w/n"
git archive 5d54654e3bb0908e1baf78297bfe09ddadd5831d research/sol_p1 support/guideline.json |tar -xC "$w/s"
src=082eacb777798609345c65c225ea1030fdbd1e2e:research/p1_shared
git show "$src/panel_v1_dev24.jsonl" > "$w/dev"
for file in queries certs; do git show "$src/dev_pilot/dev24_$file.jsonl" > "$w/$file"; done
exe="$w/probe/release/examples/cross_trace"
if [[ ${1:-} == full ]]; then
    (cd "$w/n" && CARGO_TARGET_DIR="$w/n/target" cargo build -j2 --offline --release --locked -p blockfish --features block-stacker --example wp_p1_contract_audit)
    bash "$d/build.sh" "$w/probe" --rank
    python3 "$d/dev.py" "$w" "$exe" 1 2
    python3 "$d/dev.py" "$w" "$exe" 4 15 17 18
    for task in second check4 compare; do python3 "$d/$task.py" "$w" "$exe"; done
fi
python3 "$d/summary.py" "$w" "$exe"
