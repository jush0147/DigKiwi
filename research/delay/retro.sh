#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}/retro-build
mkdir -p "$out"
# The outer side of the retrospective search permits high stacks.
# 17 initial rows + 12 * 4 plus four rows for reading the top slice.
sed 's/array<uint16_t,32>/array<uint16_t,72>/;s/assert(i<32/assert(i<72/' research/exit_cost/frontier.cpp > "$out/room.h"
sed 's|#include "../exit_cost/frontier.cpp"|#include "room.h"|' research/attainable/front.cpp > "$out/front.h"
sed -e '/^int main(/,$d' -e 's|#include "../attainable/front.cpp"|#include "front.h"|' -e '/if(i+g>=20)return false;/d;/if(next.c.n+ng>20)return false;/d' research/stop_search/prove.cpp > "$out/base.h"
g++ -std=c++20 -O3 -Iresearch/exit_cost -Iresearch/stop_search -I"$out" research/delay/retro.cpp -o "$out/retro"
sed '/^int need\[/,$d' research/frontier5/outer.cpp > "$out/art.h"
g++ -std=c++20 -O3 -march=native -I"$out" research/delay/cross12.cpp -o "$out/cross12"
