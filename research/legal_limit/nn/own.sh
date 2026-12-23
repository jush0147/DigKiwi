#!/usr/bin/env bash
# One more round for a network that gives the whole value: it goes on learning from its own games.
# Usage: own.sh NET MINUTES LAMBDA   with BIN, OUT, SEE, TABLES (a table file, only for its size) and DATA_IN
# (part-*.log of that player) set
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export FROM=$1
head -c "$(stat -L -c %s "$TABLES")" /dev/zero > "$DATA_IN/zero.bin"
"$BIN/exit_value" aim "$DATA_IN/zero.bin" "$3" $(printf "none+$1=%s " "$DATA_IN"/part-*.log)
python3 -m venv "$DATA_IN/venv"
"$DATA_IN/venv/bin/pip" install -q numpy
"$DATA_IN/venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
"$DATA_IN/venv/bin/python" "$here/train.py" "$OUT/net.bin" 1024,256,64 "$2" "$DATA_IN"/part-*.log | tee "$OUT/fit.txt"
