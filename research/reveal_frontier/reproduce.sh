#!/usr/bin/env bash
# Linux x86-64 from repository root, full history and external PYTHONPATH.
set -euo pipefail
k=research/reveal_frontier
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
python3 -B "$k/outcomes3.py" "$mode" "$b" "$d/blind"
node "$k/previous.mjs"
node "$k/examples.mjs" "$d/dev"
node "$k/triple.mjs" "$d/dev"
python3 "$k/diagram6.py" "$d/dev"
for f in examples.json six.svg triple.json;do cmp "$k/dev/$f" "$d/dev/$f";done
cmp <(gzip -cd "$d/dev/witness.gz") <(gzip -cd "$k/dev/witness.gz")
node "$k/pareto.mjs" "$d/blind" "$d/blind"
mv "$d/blind/times.json" "$d/blind/new-times.json"
cp "$k/blind/"{times,paired}.json "$d/blind/"
python3 "$k/report.py" "$d/blind" "$d/blind"
python3 "$k/support.py" "$d/blind" "$d/blind"
for f in 119.json trade.json support.json report.json counts.csv;do cmp "$d/blind/$f" "$k/blind/$f";done
node "$k/timing.mjs" "$d/blind" "$d"
echo "Audit passed, local clocks in $d/blind/new-times.json and $d/paired.json"
