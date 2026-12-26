#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/target/ref/research/second_hole"
python3 score.py short alt triggers.csv >target/shortstats
python3 native.py >target/newnative
cmp native.txt target/newnative
python3 report.py >summary.txt
python3 look.py >target/look
cmp target/look look.txt
python3 early.py >target/earlylog
python3 relaxed.py >target/relaxed
cmp target/relaxed relaxed.txt
