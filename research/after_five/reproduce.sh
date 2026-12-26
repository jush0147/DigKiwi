#!/usr/bin/env bash
set -euo pipefail
A=research/after_five
out=${1:?fresh build directory}
mkdir -p "$out/check"
bash "$A/build.sh" "$out"
python3 "$A/verify8.py" "$out" "$out/check"
python3 "$A/report8.py" "$out/check" "$out/check"
python3 "$A/case5.py" "$out" "$out/check"
python3 "$A/complete.py" "$out" "$A/results" "${2:-check}"
for src in "$A"/results/*; do
    if [[ $(basename "$src") == untruncated.gz ]]; then continue; fi
    twin=$out/check/$(basename "$src")
    if [[ $src == *.gz ]]; then
        gzip -t "$src" "$twin"
        cmp <(gzip -dc "$src") <(gzip -dc "$twin")
    else
        cmp "$src" "$twin"
    fi
done
echo 'All seven comparisons and archived evidence match.'
