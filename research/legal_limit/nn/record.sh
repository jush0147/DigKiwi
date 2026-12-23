#!/usr/bin/env bash
# Writes luck-free boards of the best dense network of round two, one piece of the recording per job.
# Usage: record.sh PART   with BIN, OUT, DATA set and the nets in the batch branch. Part 0 also keeps the net.
set -euo pipefail
from=../batch/research/batch/results
gunzip -c $from/nets-self/small.bin.gz > "$DATA/small.bin"
cp $from/nn-1024-256-64/net.bin "$DATA/dense.bin"
sha256sum "$DATA"/{small,dense}.bin | cut -c1-64 > "$OUT/sha256.txt"
CLEAN=1 "$BIN/exit_value" log "$DATA/part-$1.log" "$DATA/small.bin+$DATA/dense.bin" 16 "${LOCKS:-1000000}" $((5000 + $1)) | tee "$OUT/log.txt"
[ "$1" = 0 ] || rm "$DATA"/{small,dense}.bin
