#!/usr/bin/env bash
# Run from repository root on Linux. Full mode uses a fresh checkout for outputs.
set -euo pipefail
d=research/nine/p1/cross
v=$d/validation
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
mkdir "$w/n" "$w/s"
git archive 127774994b92e74cb13a6cf46e7187d7dbddc7d3 Cargo.lock Cargo.toml blockfish-engine block-stacker blockfish-client support blockfish.proto |tar -xC "$w/n"
git archive 5d54654e3bb0908e1baf78297bfe09ddadd5831d research/sol_p1 support/guideline.json |tar -xC "$w/s"
git show 082eacb777798609345c65c225ea1030fdbd1e2e:research/p1_shared/panel_v1_val24.jsonl > "$w/val"
exe="$w/probe/release/examples/cross_trace"
cp -r "$d" "$w/cross"
# Keep the old audit.py imports' relative case.json available.
cp "$d/../case.json" "$w/case.json"
v="$w/cross/validation"
if [[ ${1:-} == full ]]; then
    (cd "$w/n" && CARGO_TARGET_DIR="$w/n/target" cargo build -j2 --offline --release --locked -p blockfish --features block-stacker --example wp_p1_contract_audit)
    bash "$d/build.sh" "$w/probe" --rank
    for stage in first seven second six; do rm -f "$v/$stage.jsonl"; done
    python3 "$v/run.py" "$w" "$exe"
    python3 "$v/extra.py" "$w" "$exe"
fi
python3 "$v/check_exchange.py" "$w"
python3 "$v/report.py" "$w" "$exe"
python3 "$v/diagnose.py" "$w" "$exe"
for f in summary.csv policies.json loss.json;do cmp "$v/$f" "$d/validation/$f";done
