#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# -gt 1 || (${1:-} != quick && $# != 0) ]]; then
    echo 'usage: bash check.sh [quick]' >&2
    exit 2
fi
export PYTHONHASHSEED=0
unset PYTHONOPTIMIZE
cargo build --release --locked
python3 source.py >target/sourcelog
python3 variation.py
for f in input v; do
    xz -dc "evidence/$f.xz" | cmp - "target/$f"
    if [[ ${1:-} == quick ]]; then
        xz -dc "evidence/$f.result.xz" >"target/$f.result"
    else
        bash parallel.sh "$f"
        xz -dc "evidence/$f.result.xz" | cmp - "target/$f.result"
    fi
    echo "$f tables ready"
done
for step in score menus proof confirm report pack; do
    python3 "${step}.py" > "target/${step}log"
done
for f in summary menus proofs vsummary selected packing; do
    xz -dc "evidence/$f.xz" | cmp - "target/$f"
done
for f in source score menus proof confirm report pack; do
    cmp "evidence/${f}log" "target/${f}log"
done
cat target/prooflog target/reportlog
echo 'Evidence matches.'
