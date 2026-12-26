#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export CARGO_TARGET_DIR="$PWD/target"
mkdir -p target
cargo build --release --locked
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
target/release/variants <target/roots >target/options
python3 select.py
python3 probe.py
if [[ ${1:-check} == full ]]; then
    time bash batch.sh target/roots lazy >target/main
    cmp target/main <(xz -dc hits.xz)
    time bash batch.sh target/short lazy >target/alt
    cmp target/alt <(xz -dc alt.xz)
else
    xz -dc hits.xz >target/main
    xz -dc alt.xz >target/alt
fi
python3 score.py roots main target/points.csv >target/stats
cmp stats.txt target/stats
cmp points.csv target/points.csv
python3 score.py short alt target/triggers.csv
cmp triggers.csv target/triggers.csv
python3 frontier.py roots main target/points.csv target/frontier >target/counts
cmp frontier.txt target/counts
cmp frontier.jsonl target/frontier
python3 relaxed.py >target/relaxed
cmp relaxed.txt target/relaxed
python3 witness.py >target/examples
cmp examples.txt target/examples
cmp target/replay <(xz -dc replay.xz)
python3 envelope.py >target/envelope
cmp envelope.txt target/envelope
cmp target/replay <(xz -dc envelope.xz)
python3 early.py >target/earlylog
cmp early.txt target/earlylog
cmp bounds.csv target/bounds.csv
cmp target/early <(xz -dc early.xz)
python3 look.py >target/look
cmp look.txt target/look
python3 native.py >target/native
cmp native.txt target/native
python3 report.py >target/summary
cmp summary.txt target/summary
cmp choice.csv target/choice.csv
echo 'All main checks passed.'
