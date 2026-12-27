#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
split -n l/4 -d target/roots target/sub
pids=()
for n in 00 01 02 03;do
    target/release/multi-return <"target/sub$n" >"target/results$n" &
    pids+=("$!")
done
for p in "${pids[@]}";do wait "$p";done
cat target/results{00,01,02,03} >target/paths
