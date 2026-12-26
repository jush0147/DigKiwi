#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
sed '/^int main(/,$d' research/deadline_cost/ten.cpp > "$out/ten-impl.h"
g++ -std=c++20 -O3 -march=native -Iresearch/stop_search -iquote "$out" research/deadline_cost/ledger.cpp -o "$out/ledger"
