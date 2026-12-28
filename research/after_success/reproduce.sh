#!/usr/bin/env bash
# Linux x86-64. Run from repository root with PYTHONPATH set to the pinned reconstructor.
set -euo pipefail
work=$1
mode=${2:-audit}
k=research/after_success
s=research/exit_map/blind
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
python3 -B "$k/outcomes2.py" "$mode" "$b" "$d/blind"
node "$k/scan.mjs" "$s" "$d/dev" 128 forward
cmp "$d/dev/cases.jsonl" "$k/dev/cases.jsonl"
node "$k/case.mjs" "$d/dev"
node "$k/signals.mjs" "$d/dev"
node "$k/motion.mjs" "$d/dev"
for f in covers.jsonl signals.json motion.json;do cmp "$d/dev/$f" "$k/dev/$f";done
for f in routes.gz witness.gz;do cmp <(gzip -cd "$d/dev/$f") <(gzip -cd "$k/dev/$f");done
node "$k/check11.mjs" "$d/blind"
node "$k/bit.mjs" "$d/blind"
for f in check11.json bit.json;do cmp "$d/blind/$f" "$k/blind/$f";done
cmp <(gzip -cd "$d/blind/keys11.gz") <(gzip -cd "$k/blind/keys11.gz")
python3 "$k/draw_cases.py" "$d"
for f in early.svg motion.svg;do cmp "$d/$f" "$k/$f";done
for p in blind dev;do
  if [[ "$p" == blind ]];then games="$k/blind";else games=$s;fi
  mv "$d/$p/times.json" "$d/$p/new-times.json"
  cp "$k/$p/times.json" "$d/$p/times.json"
  python3 "$k/report.py" "$d/$p" "$games" "$d/$p"
  for f in counts.csv report.json; do cmp "$d/$p/$f" "$k/$p/$f";done
done
echo "Audit passed, repeat clocks in $d/{dev,blind}/new-times.json"
