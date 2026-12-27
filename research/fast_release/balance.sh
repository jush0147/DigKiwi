#!/usr/bin/env bash
set -euo pipefail
b=${1:?existing study build}
k=research/fast_release
g++ -march=native -O3 -Wall -Wextra -std=c++20 -iquote "$b" -Iresearch/stop_search "$k/balance.cpp" -o "$b/balance"
PYTHONPATH="$k:$PYTHONPATH" python3 - "$b" <<'PY'
from jobs9 import *
import subprocess
b=Path(sys.argv[1])
s=HERE/'blind'
with (b/'balance.txt').open('w') as dest:
    subprocess.run([b/'balance'],input=encode([*rules(),*inputs(s,s).values()]),stdout=dest,text=True,check=True)
PY
