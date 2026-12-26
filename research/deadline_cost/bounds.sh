#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
sed '/^int need\[/,$d' research/frontier5/outer.cpp > "$out/art.h"
# Let the caller select one optional intermediate deadline.
sed 's/12-goals+j/10-goals+j/; /if(j<5)allowance/d' research/delay/cross12.cpp > "$out/outer10.cpp"
g++ -std=c++20 -O3 -march=native "$out/outer10.cpp" -o "$out/outer10"
