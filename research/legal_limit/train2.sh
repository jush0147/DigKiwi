#!/usr/bin/env bash
# Second round: trains one net on the boards that big.bin played, and lets it play.
# Usage: train2.sh KIND START RATE LAMBDA PASSES   with NET, BIN, OUT, DATA and DATA_IN set
# START is big, small or old (the net of study #90).
set -euo pipefail
start=$DATA_IN/$2.bin
[ "$2" = old ] && start=$NET
logs=()
for f in "$DATA_IN"/*.log; do logs+=("$DATA_IN/big.bin=$f"); done
KIND=$1 "$BIN/exit_value" fit "$DATA/net.bin" "$start" "$4" "$3" "$5" "${logs[@]}" | tee "$OUT/fit.txt"
sha256sum "$DATA/net.bin" | cut -c1-64 > "$OUT/sha256.txt"
# The same seeds as the first round.
{
  "$BIN/exit_value" measure "$DATA/net.bin" 16 0 $((2 * ${LOCKS:-100000})) 41
  "$BIN/exit_value" measure "$DATA/net.bin" 64 64 "${LOCKS:-100000}" 42
} | sed 's#^[^ ]*/##' | tee "$OUT/play.txt"
judge=16:9:0:2:16
seq 9100 9139 | xargs -P 4 -I{} sh -c 'echo {} | "$BIN/limit" "$NET" doubts 300 64 64 "$NET='$judge'" "$DATA/net.bin='$judge'" "$DATA/net.bin=16:9:0:0:0" > "$OUT/{}.one" 2>/dev/null'
cat "$OUT"/*.one > "$OUT/doubts.csv"
rm "$OUT"/*.one
