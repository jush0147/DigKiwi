#!/bin/bash
set -eu
mkdir -p data
export work="$1" split="$2"
seq 1 24 | xargs -P 3 -I@ bash -c 'f=$(printf "data/%s%02d.json.gz" "$split" @); test -e "$f" || python3 run.py "$work" "$split" @'
