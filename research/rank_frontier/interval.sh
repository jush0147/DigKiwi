#!/usr/bin/env bash
set -eu
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
g++ -std=c++17 -Wall -Wextra -O3 -march=x86-64-v3 -fopenmp interval.cpp -o target/interval
target/interval
