#!/usr/bin/env bash
set -eu
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
g++ -std=c++17 -Wall -Wextra -O3 -march=x86-64-v3 project.cpp -o target/project
xz -dc ../rolling_graph/trial.xz | target/project 320 >target/project.csv
xz -3c target/project.csv > target/project.csv.xz
python3 summarize.py target/project.csv.xz >target/summary.txt
