#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mode=${1:-saved}
case "$mode" in saved|live|normal|deep) ;; *) exit 2;; esac
python3 -c 'import sys; sys.exit(not __debug__)'
mkdir -p target
compare() {
    xz -dc "evidence/$1.xz" | cmp - "target/$1"
}
xz -dc ../refill_composition/evidence/data.xz >target/data
if [[ "$mode" != saved ]]; then
    cargo build --locked --release
    cargo test --locked --release --bin split-refill
    if [[ "$mode" == live ]]; then
        target/release/split-refill policy curve stage <target/data >target/stagecurve
        compare stagecurve
        tail -1 target/stagecurve
        exit 0
    fi
fi
xz -dc ../incremental_refill/evidence/warm.xz >target/warm
xz -dc regression/before.xz >target/before
logs=(stagefirst11 stagefirst21 stagefirst22 stagecurve curve wait rounded uniform)
if [[ "$mode" == saved ]]; then
    for name in "${logs[@]}" bounds report; do
        xz -dc "evidence/$name.xz" >"target/$name"
    done
    cp target/warm target/exact
else
    target/release/split-refill 0 <target/data >target/exact 2>target/report
    cmp target/exact target/warm
    compare report
    target/release/split-refill 0 bounds <target/data >target/bounds 2>target/interval-counts
    compare bounds
    if [[ "$mode" == deep ]]; then
        target/release/split-refill 0 audit <target/data >target/audit 2>target/audit-log
        cmp target/audit target/warm
        cmp target/audit-log target/report
        python3 measure.py | tee target/timing
        cmp target/reference-log evidence/reference-log
    else
        python3 measure.py "${logs[@]}" | tee target/timing
    fi
    for name in "${logs[@]}"; do compare "$name"; done
    python3 witness.py >target/witness
    cmp evidence/witness target/witness
    compare stagefirst11-keys
    compare stagefirst22-keys
fi
python3 verify.py >target/verify
cmp evidence/verify target/verify
echo "Passed $mode."
