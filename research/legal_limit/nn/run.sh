#!/usr/bin/env bash
# Trains one dense network on the boards of the second recording, on top of the retrained tables.
# Usage: run.sh ARCH MINUTES LAMBDA   with BIN, OUT and DATA_IN set, and the settings of train.py
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
logs=("$DATA_IN"/part-*.log)
"$BIN/exit_value" aim "$DATA_IN/small.bin" "$3" "${logs[@]/#/$DATA_IN/big.bin=}"
python3 -m venv "$DATA_IN/venv"
"$DATA_IN/venv/bin/pip" install -q numpy
"$DATA_IN/venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
"$DATA_IN/venv/bin/python" "$here/train.py" "$OUT/net.bin" "$1" "$2" "${logs[@]}" | tee "$OUT/fit.txt"
