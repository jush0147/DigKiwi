#!/usr/bin/env bash
# Trains one dense network on the third recording, on top of the same tables as round two.
# Usage: run3.sh ARCH MINUTES LAMBDA   with BIN, OUT and DATA_IN set, and the settings of train.py
# TABLES=none trains a network that needs no tables. START=NAME continues that network of round two.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
player=$DATA_IN/small.bin+$DATA_IN/dense.bin
tables=$DATA_IN/small.bin
if [ "${TABLES:-}" = none ]; then
  tables=$DATA_IN/zero.bin
  head -c "$(stat -c %s "$DATA_IN/small.bin")" /dev/zero > "$tables"
fi
if [ -n "${START:-}" ]; then
  export FROM=$PWD/../batch/research/batch/results/$START/net.bin
fi
logs=("$DATA_IN"/part-*.log)
"$BIN/exit_value" aim "$tables" "$3" "${logs[@]/#/$player=}"
python3 -m venv "$DATA_IN/venv"
"$DATA_IN/venv/bin/pip" install -q numpy
"$DATA_IN/venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
"$DATA_IN/venv/bin/python" "$here/train.py" "$OUT/net.bin" "$1" "$2" "${logs[@]}" | tee "$OUT/fit.txt"
