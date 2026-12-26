#!/usr/bin/env bash
set -euo pipefail
D=research/equal_time
out=${1:?existing build directory}
g++ -std=c++20 -O3 -march=native -Wall -Wextra -Iresearch/stop_search -I"$out" "$D/window.cpp" -o "$out/window"
python3 "$D/window.py" "$D/blind" "$out" "$2"
