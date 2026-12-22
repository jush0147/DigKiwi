#!/bin/bash
# From an unmodified checkout, run in research/visible_bridges.
set -euo pipefail
cargo build --release --locked
python3 study.py --old >target/reold.txt
cmp old.txt target/reold.txt
cmp old.csv target/old.csv
python3 study.py >target/refresh.txt
cmp fresh.txt target/refresh.txt
cmp games.csv target/games.csv
cmp fresh.csv target/fresh.csv
for x in fresh old; do cmp <(xz -dc "$x.xz.out") "target/$x.out"; done
target/release/pair >target/pair.txt
cmp pair.txt target/pair.txt
python3 examples.py >target/examples.txt
target/release/verify examples <target/starts.jsonl >>target/examples.txt
for x in class.csv starts.jsonl examples.txt; do cmp "$x" "target/$x"; done
bash fork.sh
cmp fork.txt target/fork.txt
cmp fork.jsonl target/fork.jsonl
cmp split.out target/split.out
python3 strip.py >target/strip.txt
cmp strip.txt target/strip.txt
bash three.sh 2>target/three.log
grep '^TIO' target/three.log >target/thresholds.txt
cmp thresholds.txt target/thresholds.txt
target/release/replay3 >target/policy.csv 2>target/policy.txt
diff -r triples target/triples
cmp policy.txt target/policy.txt
cmp policy.csv target/policy.csv
python3 weights.py >target/weights.txt
cmp weights.txt target/weights.txt
echo "Tables, replays, projections and thresholds agree."
for x in fresh old; do bash cross.sh "$x" >target/"$x".checks; cmp "$x".checks target/"$x".checks; done
echo "Native checks agree."
