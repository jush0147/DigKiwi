#!/usr/bin/env bash
# Linux x86-64. Run from repository root with PYTHONPATH set as in METHOD.md.
set -euo pipefail
k=research/essential_moves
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
python3 -B "$k/games.py" "$mode" "$b" "$d/blind"
cmp <(gzip -cd "$k/blind/full.gz") <(gzip -cd "$d/blind/full.gz")
node "$k/forward.mjs" "$d/dev"
cmp "$k/dev/forward.json" "$d/dev/forward.json"
cmp <(gzip -cd "$k/dev/keys.gz") <(gzip -cd "$d/dev/keys.gz")
node "$k/case71.mjs" "$k/blind" "$d/blind"
cmp <(gzip -cd "$k/blind/case71.gz") <(gzip -cd "$d/blind/case71.gz")
node "$k/ratios.mjs" "$d/blind" "$d/blind"
for f in times selection;do
  mv "$d/blind/$f.json" "$d/blind/local-$f.json"
  cp "$k/blind/$f.json" "$d/blind/"
done
python3 "$k/report.py" "$d/blind" "$d/blind"
for f in case71.json ratios.json report.json counts.csv;do
  cmp "$k/blind/$f" "$d/blind/$f"
done
echo "Audit passed, fresh clocks at $d/blind/local-*.json"
