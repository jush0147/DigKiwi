#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
cargo build --locked --release
g++ -std=c++20 -Wall -Wextra -pedantic -O3 cuts.cpp -o target/cuts
# cert.py uses its own Stacker closures and does not read the graph.
python3 cert.py >target/checks &
certificate_pid=$!
target/release/dig-languages >target/table
python3 audit.py >target/audit &
audit_pid=$!
for m in 1 2 0; do
    target/cuts "$m" >"target/res$m"
    cmp "target/res$m" "evidence/res$m"
done
python3 bags.py >target/bags &
bags_pid=$!
python3 reverse.py 1 >target/second
python3 fork.py >target/fork
wait "$bags_pid"
wait "$audit_pid"
wait "$certificate_pid"
for name in bags audit checks second fork; do
    cmp "target/$name" "evidence/$name"
done
for name in table trace1 solutions1 affected examples; do
    xz -dc "evidence/$name.xz" | cmp - "target/$name"
done
echo 'All dig-language checks passed.'
