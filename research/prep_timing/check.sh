#!/bin/bash
# Run in research/prep_timing. No network needed after dependencies are cached.
set -euo pipefail
cargo build --release --locked
python3 positions.py ../visible_bridges/fresh.xz >target/roots
xz -dc dev.xz >target/results
python3 measure.py target/roots target/results target/dev.csv >target/dev.txt
cmp dev.csv target/dev.csv
cmp dev.txt target/dev.txt
python3 - <<'PY'
from fractions import Fraction as F
import csv
from itertools import zip_longest
def read(p):
    with open(p) as f:yield from csv.DictReader(f)
for a,b in zip_longest(read('dev.csv'),read('../visible_bridges/fresh.csv')):
    assert a['id']==b['id'] and F(int(a['none']),int(a['den']))==F(int(b['live']),int(b['den']))
PY
paste target/roots target/results | target/release/replay >target/dev.checks
cmp dev.checks target/dev.checks
python3 relax.py >target/relax.txt
cmp relax.txt target/relax.txt
python3 examples.py >target/examples.txt
cmp examples.txt target/examples.txt
target/release/display >target/display.txt
cmp display.txt target/display.txt
bash batch.sh target/key native >target/key.log
cmp target/key.log target/want
echo "development comparisons passed"
python3 trial.py "$@" >target/again.txt
cmp trial.txt target/again.txt
for f in trial.csv games.csv trial.checks;do cmp "$f" "target/$f";done
xz -dc solutions.xz | cmp - target/trial.out
echo "trial comparisons passed"
awk 'FNR%25==1' target/roots target/trial.in | target/release/shadow >target/shadow.txt
cmp shadow.txt target/shadow.txt
bash height-check.sh >target/full.txt
cmp full.txt target/full.txt
echo "height comparisons passed"
