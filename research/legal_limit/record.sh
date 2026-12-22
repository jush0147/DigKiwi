#!/usr/bin/env bash
# Writes eight million luck-free boards of the net that an earlier run trained.
# Usage: record.sh PART   with BIN, OUT, DATA and DATA_IN set. Part 0 also keeps the nets.
set -euo pipefail
big=$(ls -d "$DATA_IN"/data-train-mix-*)/net.bin
sha256sum "$big" | cut -c1-64 > "$OUT/sha256.txt"
if [ "$1" = 0 ]; then
  cp "$big" "$DATA/big.bin"
  cp "$(ls -d "$DATA_IN"/data-train-small-*)/net.bin" "$DATA/small.bin"
fi
CLEAN=1 "$BIN/exit_value" log "$DATA/part-$1.log" "$big" 16 "${LOCKS:-2000000}" $((3000 + $1)) | tee "$OUT/log.txt"
