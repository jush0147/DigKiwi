#!/usr/bin/env bash
# Linux x86-64. Run from repository root with PYTHONPATH set as in METHOD.md.
set -euo pipefail
k=research/lazy_certificates
prior=research/last_dig/blind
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
mkdir "$d/check"
cp "$k/blind/draw.json" "$d/blind/"
python3 -B "$k/panel.py" "$mode" "$b" "$d/blind"
run_node() { node --max-old-space-size=8192 "$@"; }
cp "$k/blind/draw.json" "$d/check/"
run_node research/last_dig/scan.mjs "$k/blind" "$d/check"
run_node research/last_dig/delay.mjs "$d/check" --rounded
python3 -B "$k/check.py" "$d/blind" "$d/check"
mv "$d/blind/times.json" "$d/blind/local.json"
cp "$k/blind/times.json" "$d/blind/"
python3 -B "$k/report.py" "$d/blind"
for f in checked.json counts.csv report.json; do cmp "$k/blind/$f" "$d/blind/$f"; done
run_node "$k/two.mjs" "$prior" "$d/dev"
run_node "$k/tiny.mjs" "$d/dev"
for f in two tiny; do cmp "$k/dev/$f.json" "$d/dev/$f.json"; done
run_node "$k/delaycounter.mjs" "$d/blind"
cmp "$k/blind/tie.json" "$d/blind/tie.json"
run_node "$k/scan.mjs" "$prior" "$d/dev"
cmp <(gzip -cd "$k/dev/values.gz") <(gzip -cd "$d/dev/values.gz")
for f in blind dev; do
  run_node "$k/radii.mjs" "$d/$f"
  cmp "$k/$f/radii.json" "$d/$f/radii.json"
done
python3 -B "$k/spread.py" "$d"
cmp "$k/spread.json" "$d/spread.json"
python3 -B "$k/example.py" "$d"
cmp "$k/two.svg" "$d/two.svg"
echo "Audit passed. Local timing in $d/blind/local.json"
