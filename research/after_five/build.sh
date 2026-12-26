#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -Iresearch/stop_search -I"$out" research/after_five/rescue.cpp -o "$out/rescue"
