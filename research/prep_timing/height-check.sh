#!/bin/bash
# Include ALL queries from the development and registered cohorts.
set -euo pipefail
cargo build --locked --release --bin shadow --bin ceiling
target/release/ceiling >target/ceiling.txt
cmp ceiling.txt target/ceiling.txt
python3 sky.py >target/sky.txt
cmp sky.txt target/sky.txt
mkdir -p target/shards
cat target/roots target/trial.in | split -d -n r/4 - target/shards/in
printf '%s\n' target/shards/in?? | xargs -P4 -I{} bash -c 'target/release/shadow < "$1" > "$1.out"' _ {}
cat target/shards/in??.out
awk '{r+=$2;c+=$4;e+=$6;k+=$8;n+=$10}END{print "total roots",r,"comparisons",c,"empty",e,"projected_keys",k,"compared_endpoints",n}' target/shards/in??.out
