#!/usr/bin/env bash
# Sorts downloaded recordings into the folders gpu.sh expects. Usage: gpu_sort.sh THIRD FOURTH DATA
set -euo pipefail
mkdir -p "$3"/{third,plain,stray}
find "$1" -type f -exec mv -t "$3/third" {} +
cp "$2"/data-fourth-0/{small,dense}.bin "$3/plain"
cp "$2"/data-fourth-0/{small,dense}.bin "$3/stray"
for k in $(seq 0 9); do mv "$2/data-fourth-$k/part-$k.log" "$3/plain"; done
for k in $(seq 10 19); do mv "$2/data-fourth-$k/part-$k.log" "$3/stray"; done
for s in third plain stray; do
  for f in small.bin dense.bin; do [ -s "$3/$s/$f" ] || { echo "$s 缺 $f"; exit 1; }; done
  echo "$s：$(ls "$3/$s"/part-*.log | wc -l) 份，$(du -sh "$3/$s" | cut -f1)"
done
