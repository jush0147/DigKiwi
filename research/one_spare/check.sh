#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
cargo build --locked --release
python3 inputs.py >target/input
if [[ ${1:-} == deep ]]; then
    split -d -n l/3 target/input target/chunk
    pids=()
    for n in 00 01 02; do
        target/release/one-spare audit <"target/chunk$n" >"target/cmp$n" &
        pids+=("$!")
    done
    for job in "${pids[@]}"; do wait "$job"; done
    cat target/cmp00 target/cmp01 target/cmp02 >target/paths
else
    target/release/one-spare <target/input >target/paths
fi
xz -dc evidence/paths.xz | cmp - target/paths
python3 score.py >target/report &
scores=$!
python3 vary.py >target/change &
variants=$!
python3 example.py >target/ex
wait "$scores"
python3 menus.py >target/counts
python3 conflicts.py >target/graphlog &
graph=$!
python3 budget.py >target/shares &
budget=$!
wait "$variants"
python3 verify.py >target/verified
wait "$graph"
wait "$budget"
python3 direct.py >target/direct
for name in input menus collisions scripts altered; do
    xz -dc "evidence/$name.xz" | cmp - "target/$name"
done
for name in change ex report policy counts graphlog shares verified direct values.csv variants budget; do
    cmp "evidence/$name" "target/$name"
done
echo 'All local values, menus, collision certificates and replays match.'
