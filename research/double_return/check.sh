#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
export CARGO_TARGET_DIR="$PWD/target"
cargo build --release --locked
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
if [[ ${1:-quick} == full ]]; then
  time bash batch.sh target/roots lazy >target/full
  cmp target/full <(xz -dc hits.xz)
else
  xz -dc hits.xz >target/full
fi
python3 score.py target/full target/points.csv
cmp target/points.csv points.csv
target/release/variants <target/roots >target/options
python3 variants.py select
if [[ ${1:-quick} == full ]]; then
  for mode in force raw prefix drop free; do
    name=$mode
    if [[ $mode == force ]]; then name=forced; fi
    time bash batch.sh target/roots "$mode" >"target/$name"
  done
  python3 audit.py >target/stats
  cmp target/stats stats.txt
  cmp target/bounds.csv bounds.csv
  time bash batch.sh target/alt lazy >target/alt.full
  cmp target/alt.full <(xz -dc alt.xz)
  time bash batch.sh target/alt free >target/alt.free
  python3 variants.py run >target/variants
  cmp target/alternatives.csv alternatives.csv
else
  xz -dc alt.xz >target/alt.full
  cp alternatives.csv target/alternatives.csv
  python3 variants.py report >target/variants
fi
cmp target/variants variants.txt
python3 reveal.py >target/reveal
cmp target/reveal reveal.txt
python3 summarize.py >target/summary
cmp target/summary summary.txt
python3 witness.py solve >target/certs
target/release/replay <target/certs >target/replay 2>target/choices
cmp target/choices choices.txt
cmp target/replay <(xz -dc replay.xz)
python3 witness.py verify >target/examples
cmp target/examples examples.txt
python3 ceiling.py >target/ceiling
cmp target/ceiling ceiling.txt
echo 'All requested checks passed.'
