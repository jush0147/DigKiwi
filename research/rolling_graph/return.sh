#!/usr/bin/env bash
set -euo pipefail
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
g++ -std=c++17 -O3 -Wall -Wextra -march=x86-64-v3 return.cpp -o target/return
xz -dc trial.xz | target/return
