#!/usr/bin/env bash
# Run in clean copy from repository root. Full mode rewrites results.
set -euo pipefail
d=research/nine/p1/cross
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
mkdir "$w/n" "$w/s"
git archive 127774994b92e74cb13a6cf46e7187d7dbddc7d3 Cargo.lock Cargo.toml blockfish-engine block-stacker blockfish-client support blockfish.proto research/p1_contract | tar -xC "$w/n"
git archive 5d54654e3bb0908e1baf78297bfe09ddadd5831d research/sol_p1 support/guideline.json research/route_review/data/projection.jsonl.gz research/finite9_stack_test/data/stack.jsonl.gz | tar -xC "$w/s"
(cd "$w/n" && sha256sum -c research/p1_contract/SHA256SUMS.txt)
(cd "$w/s/research/sol_p1" && python3 verify.py && for id in 13718432007 13462831001 13462831112 13762741001 13718432008; do python3 verify.py "$id"; done)
python3 "$d/verify.py" "$w"
if [[ ${1:-} != full ]]; then exit 0; fi
(cd "$w/n" && CARGO_TARGET_DIR="$w/n/target" cargo build -j2 --offline --release --locked -p blockfish --features block-stacker --example wp_p1_contract_audit)
python3 "$d/audit.py" "$w"
bash "$d/build.sh" "$w/probe"
exe="$w/probe/release/examples/cross_trace"
python3 "$d/layers.py" "$w" "$exe" A 13718432007 13462831112 13762741001 13718432008 13462831001
python3 "$d/bounds.py" "$w"
python3 "$d/support.py" "$w"
bash "$d/build.sh" "$w/probe" --rank
python3 "$d/rank.py" "$w" "$exe"
python3 "$d/controls.py" "$w" "$exe"
python3 "$d/verify.py" "$w"
