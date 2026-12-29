#!/usr/bin/env bash
# Linux x86-64. Run from repository root with PYTHONPATH set as in METHOD.md.
set -euo pipefail
k=research/last_dig
prior=research/third_hole/blind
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
for panel in blind dev; do
  src=$k/blind
  if [[ "$panel" == dev ]]; then src=$prior; fi
  run_node "$k/covers.mjs" "$src" "$d/$panel"
  run_node "$k/examples.mjs" "$src" "$d/$panel"
  for f in covers examples; do cmp "$k/$panel/$f.json" "$d/$panel/$f.json"; done
  for f in cases keys; do
    cmp <(gzip -cd "$k/$panel/$f.gz") <(gzip -cd "$d/$panel/$f.gz")
  done
done
run_node "$k/audit.mjs" "$k/blind" "$d/check"
python3 -B "$k/checked.py" "$d/blind" "$d/check"
mv "$d/blind/times.json" "$d/blind/local.json"
cp "$k/blind/times.json" "$d/blind/"
python3 -B "$k/report.py" "$d/blind"
run_node "$k/flip.mjs" "$d/blind"
for f in flip.json checked.json report.json counts.csv; do cmp "$k/blind/$f" "$d/blind/$f"; done
run_node "$k/bridge.mjs" "$d/dev"
run_node "$k/audit.mjs" bridge "$d/dev"
python3 -B "$k/menu.py" "$d/dev"
for f in bridge cross menu sensitivity kernel; do cmp "$k/dev/$f.json" "$d/dev/$f.json"; done
python3 -B "$k/illustrate.py" "$d/dev" "$d"
cmp "$k/signals.svg" "$d/signals.svg"
run_node "$k/delay.mjs" "$d/blind"
run_node "$k/delay.mjs" "$prior" "$d/dev"
for f in blind dev; do cmp "$k/$f/delay.json" "$d/$f/delay.json"; done
run_node "$k/delay.mjs" "$d/blind" --rounded
run_node "$k/audit.mjs" rounded "$d/blind"
for f in changes rounded; do cmp "$k/blind/$f.json" "$d/blind/$f.json"; done
echo "Audit passed, new clocks at $d/blind/local.json"
