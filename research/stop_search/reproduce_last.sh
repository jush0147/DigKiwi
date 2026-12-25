#!/usr/bin/env bash
# Re-run the second test on the archived unconditional trajectories.
set -euo pipefail
J=research/stop_search
W=$(mktemp -d)
echo "Output at $W"
g++ -std=c++20 -O3 -march=native -Wall -Wextra "$J/prove.cpp" -o "$W/solve"
bash "$J/build_last.sh" "$W"
mkdir "$W/replica"
cp "$J"/last/{draw.json,*.jsonl.gz} "$W/replica/"
python3 "$J/last_study.py" measure "$W/replica" "$W"
for f in host.json verified.json reference.csv; do cmp "$W/replica/$f" "$J/last/$f"; done
cmp <(gzip -cd "$J/last/paths.gz") <(gzip -cd "$W/replica/paths.gz")
cmp <(cut -d, -f1-4,6- "$J/last/timing.csv") <(cut -d, -f1-4,6- "$W/replica/timing.csv")
echo "Second test matches apart from machine-dependent timings."
