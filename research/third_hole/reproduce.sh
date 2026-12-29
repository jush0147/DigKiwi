#!/usr/bin/env bash
# Linux x86-64. Run from repository root with PYTHONPATH set as in METHOD.md.
set -euo pipefail
k=research/third_hole
prior=research/essential_moves/blind
work=$1
mode=${2:-audit}
mkdir -p "$work"
b=$(cd "$work" && pwd)
d=$(mktemp -d "$b/run-XXXXXX")
mkdir -p "$d/dev" "$d/blind"
case "$mode" in
  audit) ;;
  repeat)
    export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="$b/target"
    cargo build --release --locked -p blockfish --features strata-study,block-stacker --bin digkiwi-play
    cp "$CARGO_TARGET_DIR/release/digkiwi-play" "$b/" ;;
  *) exit 2 ;;
esac
python3 -B "$k/panel3.py" "$mode" "$b" "$d/blind"
cmp <(gzip -cd "$k/blind/full.gz") <(gzip -cd "$d/blind/full.gz")
run_node() { node --max-old-space-size=8192 "$@"; }
run_node "$k/verify.mjs" "$d/blind" "$d/blind" "$d/blind"
run_node "$k/equiv.mjs" "$d/blind"
run_node "$k/trade.mjs" "$d/blind"
run_node "$k/signals.mjs" "$d/blind"
run_node "$k/verify.mjs" "$d/blind" "$d/blind" "$d/blind" trade
run_node "$k/case52.mjs" "$d/blind"
for f in checked equiv trade signals trade-check case52; do cmp "$k/blind/$f.json" "$d/blind/$f.json"; done
for f in times clocks; do
  mv "$d/blind/$f.json" "$d/blind/local-$f.json"
  cp "$k/blind/$f.json" "$d/blind/"
done
python3 -B "$k/report.py" "$d/blind"
for f in report.json counts.csv; do cmp "$k/blind/$f" "$d/blind/$f"; done
run_node "$k/scan.mjs" "$prior" "$d/dev"
run_node "$k/verify.mjs" "$prior" "$d/dev" "$d/dev"
run_node "$k/case34.mjs" "$d/dev"
run_node "$k/fourth.mjs" "$d/dev"
run_node "$k/tail71.mjs" "$prior" "$d/dev"
run_node "$k/barrier.mjs" "$d/dev"
run_node "$k/sharp.mjs" "$d/dev"
for f in values case34 tail71; do
  cmp <(gzip -cd "$k/dev/$f.gz") <(gzip -cd "$d/dev/$f.gz")
done
for f in checked case34 fourth tail71 barrier sharp; do cmp "$k/dev/$f.json" "$d/dev/$f.json"; done
python3 -B "$k/illustrate.py" "$d/dev" "$d"
cmp "$k/shift.svg" "$d/shift.svg"
echo "Audit passed, local clocks at $d/blind/local-*.json"
