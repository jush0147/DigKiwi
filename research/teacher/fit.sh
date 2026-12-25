#!/usr/bin/env bash
# Trains one network on what one teacher played. The targets lean on the network that both teachers played with.
# Usage: fit.sh PASSES   with BIN, OUT, SEED and DATA_IN (part-*.log, small.bin, dense.bin) set
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
logs=("$DATA_IN"/part-*.log)
echo "${#logs[@]} recordings, seed $SEED"
"$BIN/exit_value" aim "$DATA_IN/small.bin" 0.7 "${logs[@]/#/$DATA_IN/small.bin+$DATA_IN/dense.bin=}"
python3 -m venv "$DATA_IN/venv"
"$DATA_IN/venv/bin/pip" install -q numpy
"$DATA_IN/venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
"$DATA_IN/venv/bin/python" "$here/../legal_limit/nn/train.py" "$OUT/net.bin" 1024,256,64 "$1" "${logs[@]}" | tee "$OUT/fit.txt"
