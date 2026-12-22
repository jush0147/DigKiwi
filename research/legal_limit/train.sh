#!/usr/bin/env bash
# Trains one net on the luck-free logs and lets it play an endless race.
# Usage: train.sh KIND RATE LAMBDA PASSES   with NET, BIN, OUT, DATA and DATA_IN set
set -euo pipefail
logs=()
for f in "$DATA_IN"/*.log; do logs+=("$NET=$f"); done
KIND=$1 "$BIN/exit_value" fit "$DATA/net.bin" "$NET" "$3" "$2" "$4" "${logs[@]}" | tee "$OUT/fit.txt"
sha256sum "$DATA/net.bin" | cut -c1-64 > "$OUT/sha256.txt"
for n in "$NET" "$DATA/net.bin"; do
  "$BIN/exit_value" measure "$n" 16 0 200000 41
  "$BIN/exit_value" measure "$n" 64 64 100000 42
done | sed "s#.*/##" | tee "$OUT/play.txt"
judge=16:9:0:2:16
seq 9100 9139 | xargs -P 4 -I{} sh -c 'echo {} | "$BIN/limit" "$NET" doubts 300 64 64 "$NET='$judge'" "$DATA/net.bin='$judge'" "$DATA/net.bin=16:9:0:0:0" > "$OUT/{}.one" 2>/dev/null'
cat "$OUT"/*.one > "$OUT/doubts.csv"
rm "$OUT"/*.one
[ "$(stat -c %s "$DATA/net.bin")" -gt 20000000 ] || cp "$DATA/net.bin" "$OUT/net.bin"
