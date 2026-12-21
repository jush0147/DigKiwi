#!/usr/bin/env bash
# From repository root. Full mode needs the pinned reconstructor on PYTHONPATH.
set -euo pipefail
R=research/attainable
W=$(mktemp -d)
echo "Work directory $W"
build() {
    g++ -std=c++20 -O3 -march=native -Wall -Wextra "$R/$1.cpp" -o "$W/$1"
}
if [[ ${1-} == --cases ]]; then
    cp "$R"/results/{outer.txt,direct.txt,trees.txt.gz} "$W"
    opts=(--node-only)
elif [[ $# == 0 ]]; then
    build front
    build policy
    python3 "$R/run.py" "$W/front" "$W"
    python3 "$R/trees.py" "$W/policy" "$W"
    opts=()
else
    echo 'Only --cases is supported.' >&2
    exit 2
fi
build matrix
build all
python3 "$R/independent.py" "$W/matrix" "$W"
python3 "$R/cover.py" "$W/all" "$W"
python3 "$R/analyze.py" "$W"
python3 "$R/verify.py" "$W" "${opts[@]}"
python3 "$R/figure.py" "$W"
for f in "$R"/results/*; do
    if [[ ${f##*/} == trees.txt.gz ]]; then
        cmp <(gzip -dc "$f") <(gzip -dc "$W/trees.txt.gz")
    elif [[ ${f##*/} != replay.json || $# == 0 ]]; then
        cmp "$f" "$W/${f##*/}"
    fi
done
echo 'All requested checks passed.'
