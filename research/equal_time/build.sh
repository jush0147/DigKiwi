#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -Iresearch/stop_search -I"$out" research/equal_time/enumerate.cpp -o "$out/enumerate"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -Iresearch/stop_search -I"$out" research/equal_time/access.cpp -o "$out/access"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -Iresearch/stop_search -I"$out" research/eighth/reach.cpp -o "$out/reach"
