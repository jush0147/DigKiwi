#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/target/ref/research/second_hole"
python3 score.py roots main points.csv >stats.txt
python3 frontier.py roots main points.csv frontier.jsonl >frontier.txt
xz -1 -c target/main >hits.xz
(
    cd ../window_code
    python3 evaluate.py >target/rows
    python3 capacity.py >target/cap
    cmp target/packing packing.json
    python3 static.py >target/fixed
    python3 reference.py >target/independent
    (cd ../../../.. && python3 clique.py >target/ref/research/window_code/target/codebook)
)
(
    cd ../sharp_bound
    cp ../second_hole/target/roots target/roots
    python3 guards.py >target/guards
)
