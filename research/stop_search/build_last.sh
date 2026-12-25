#!/usr/bin/env bash
set -euo pipefail
out=${1:?output directory}
J=research/stop_search
mkdir -p "$out"
patch -o "$out/last.cpp" "$J/prove.cpp" -i "$J/last.patch"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -I"$J" "$out/last.cpp" -o "$out/last"
