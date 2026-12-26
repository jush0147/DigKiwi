#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
bash research/equal_time/single_build.sh "$out"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -Iresearch/stop_search -I"$out" research/frontier5/schedule.cpp -o "$out/schedule"
g++ -std=c++20 -O3 -march=native -Wall -Wextra research/frontier5/outer.cpp -o "$out/outer"
