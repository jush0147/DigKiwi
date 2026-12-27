#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
sed '/^int main(/,$d' research/shortlists/joint.cpp > "$out/joint_impl.h"
for file in research/shortlists/joint research/continuation_cost/exit research/continuation_cost/stair research/continuation_cost/menu research/continuation_cost/watch;do
    g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search "$file.cpp" -o "$out/${file##*/}"
done
sed '/^int need\[/,$d' research/frontier5/outer.cpp > "$out/art.h"
sed '/^int main(/,$d' research/rejoin/art.cpp > "$out/art_impl.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/rejoin research/continuation_cost/outer.cpp -o "$out/outer"
