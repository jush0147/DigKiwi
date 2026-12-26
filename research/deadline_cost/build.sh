#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
bash research/delay/build.sh "$out" "${2:-}"
g++ -std=c++20 -Wall -Wextra -O3 -march=native -Iresearch/stop_search -I"$out" research/deadline_cost/ten.cpp -o "$out/ten"
