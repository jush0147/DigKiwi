#!/usr/bin/env bash
set -euo pipefail
b=${1:?existing build path}
sed '/^int need\[/,$d' research/frontier5/outer.cpp >"$b/art.h"
sed '/^int main(/,$d' research/rejoin/art.cpp >"$b/art_paths.h"
g++ -O3 -march=native -std=c++20 -Wall -Wextra -Iresearch/rejoin -iquote "$b" research/shape_credit/art_cycle.cpp -o "$b/art_cycle"
g++ -O3 -march=native -std=c++20 -Wall -Wextra -Iresearch/rejoin -iquote "$b" research/shape_credit/case7.cpp -o "$b/case7"
