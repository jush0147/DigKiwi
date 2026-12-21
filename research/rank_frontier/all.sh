#!/usr/bin/env bash
set -euo pipefail
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
g++ -std=c++17 -Wall -Wextra -O3 -march=x86-64-v3 all.cpp -o target/all
xz -dc trial.xz | target/all
