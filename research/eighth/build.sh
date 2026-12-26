#!/usr/bin/env bash
set -euo pipefail
Z=research/eighth
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
for module in exits reach masks bags; do
    g++ -std=c++20 -O3 -march=native -Wall -Wextra -Iresearch/stop_search -I"$out" "$Z/$module.cpp" -o "$out/$module"
done
