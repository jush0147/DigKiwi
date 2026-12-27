#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search research/rejoin/join.cpp -o "$out/join"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search research/rejoin/dig.cpp -o "$out/dig"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search research/rejoin/peek.cpp -o "$out/peek"
sed '/^int need\[/,$d' research/frontier5/outer.cpp > "$out/art.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" research/rejoin/art.cpp -o "$out/art"
sed '/^int main(/,$d' research/rejoin/peek.cpp > "$out/peek_impl.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search research/rejoin/early.cpp -o "$out/early"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search research/rejoin/late.cpp -o "$out/late"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/stop_search research/rejoin/timing.cpp -o "$out/timing"
sed '/^int main(/,$d' research/rejoin/art.cpp > "$out/art_impl.h"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$out" -Iresearch/rejoin research/rejoin/paircheck.cpp -o "$out/paircheck"
