#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONOPTIMIZE
python3 exchange.py
if [ "$#" -gt 0 ]; then
    "$1" --eval-jsonl data/pilot.jsonl data/pilot_out.jsonl 2000
    "$1" --eval-jsonl data/requests.jsonl data/neon.jsonl 2000
fi
prlimit --as=1610612736 -- python3 negative.py
python3 join.py
python3 control.py "$@"
python3 test_exchange.py
