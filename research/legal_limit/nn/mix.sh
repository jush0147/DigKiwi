#!/usr/bin/env bash
# Goes on training a network that gives the whole value, on the third recording and, when DATA_MORE holds any,
# also on games of its own. Neither is dropped, so nothing it knew goes out of sight.
# Usage: mix.sh NET MINUTES LAMBDA   with BIN, OUT and SEE set, DATA_IN = the third recording, DATA_MORE = part-*.log of NET
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export FROM=$1
zero=$DATA_IN/zero.bin
head -c "$(stat -c %s "$DATA_IN/small.bin")" /dev/zero > "$zero"
old=("$DATA_IN"/part-*.log)
WHOLE=1 "$BIN/exit_value" aim "$zero" "$3" "${old[@]/#/$DATA_IN/small.bin+$DATA_IN/dense.bin=}"
shopt -s nullglob
own=("${DATA_MORE:-/nowhere}"/part-*.log)
[ ${#own[@]} = 0 ] || "$BIN/exit_value" aim "$zero" "$3" "${own[@]/#/none+$1=}"
python3 -m venv "$DATA_IN/venv"
"$DATA_IN/venv/bin/pip" install -q numpy
"$DATA_IN/venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
echo "old ${#old[@]} logs, own ${#own[@]}" | tee "$OUT/logs.txt"
"$DATA_IN/venv/bin/python" "$here/train.py" "$OUT/net.bin" 1024,256,64 "$2" "${old[@]}" "${own[@]}" | tee "$OUT/fit.txt"
