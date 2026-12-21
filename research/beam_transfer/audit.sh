#!/usr/bin/env bash
set -eu
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
python3 control.py
g++ -O3 -std=c++17 -march=x86-64-v3 -Wall -Wextra bench.cpp -o target/bench
xz -dc ../refill_windows/trial.xz | target/bench "${1:-48}"
