#!/usr/bin/env bash
set -euo pipefail
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
g++ -O3 -std=c++17 -march=x86-64-v3 -Wall -Wextra provenance.cpp -o target/provenance
xz -dc trial.xz | target/provenance
