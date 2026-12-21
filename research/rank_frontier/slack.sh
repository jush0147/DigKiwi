#!/usr/bin/env bash
set -eu
mkdir -p target
python3 ../three_digs/shapes.py target/shapes
g++ -std=c++17 -Wall -Wextra -O3 -march=x86-64-v3 slack.cpp -o target/slack
xz -dc ../rolling_graph/trial.xz | target/slack >target/slack.csv
python3 - <<'PY'
import csv
with open("target/slack.csv") as f:
    a=list(csv.DictReader(f))
for j in (2,3,4,5,0):
    print(j,{k:sum(int(r[k]) for r in a if j==0 or int(r["depth"])==j) for k in list(a[0])[2:]})
PY
