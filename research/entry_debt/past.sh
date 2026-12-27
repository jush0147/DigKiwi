#!/usr/bin/env bash
set -euo pipefail
b=${1:?built directory}
# A separate hindsight query for previously unresolved ten-lock examples.
sed 's/Engine e\[6\]/Engine e[9]/;s/Move path\[6\]/Move path[9]/;s/due\[7\]/due[10]/;s/u<=6/u<=9/;s/slack<=2\&\&t<6/slack<=6\&\&t<9/;s/target=due\[6\]/target=due[9]/' research/shortlists/joint.cpp > "$b/nine.cpp"
for file in "$b/nine" research/entry_debt/suffixes;do
    g++ -std=c++20 -march=native -O3 -Wall -Wextra -Iresearch/stop_search -iquote "$b" "$file.cpp" -o "$b/${file##*/}"
done
