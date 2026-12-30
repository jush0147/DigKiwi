#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p target
mode=${1:-saved}
case "$mode" in saved|native|deep|bench) ;; *) exit 2;; esac
python3 -c 'import sys; sys.exit(not __debug__)'
xz -dc ../refill_composition/evidence/data.xz >target/data
compare() { xz -dc "evidence/$1.xz" | cmp - "target/$1"; }
if [[ $mode == saved ]]; then
    for f in gate full exact answers; do xz -dc "evidence/$f.xz" >"target/$f"; done
else
    cargo build --release --locked
    cargo test --release --locked --bin refill-gate
    bin=target/release/refill-gate
    "$bin" <target/data >target/gate
    "$bin" full <target/data >target/full
    "$bin" exact <target/data >target/exact 2>target/current-log
    cmp target/current-log evidence/audit-log
    python3 verify.py prepare
    "$bin" single <target/queries >target/answers 2>target/single-log
    cmp target/single-log evidence/single-log
    for f in gate full exact answers; do compare "$f"; done
fi
python3 verify.py >target/results
cmp target/results evidence/results
compare census
compare inputs
python3 obstruction.py >target/blocked
cmp target/blocked evidence/blocked
if [[ $mode != saved ]]; then
    target/release/verify <target/inputs >target/traces
    python3 native.py >target/native
    cmp target/native evidence/native
fi
if [[ $mode == deep ]]; then
    "$bin" exact audit <target/data >target/audited 2>target/audit-log
    cmp target/audit-log evidence/audit-log
    cmp target/audited target/exact
    for args in 'raw' 'full exact' 'exact forward'; do
        read -ra opt <<<"$args"
        "$bin" "${opt[@]}" <target/data | cmp - target/exact
    done
fi
if [[ $mode == bench ]]; then
    (cd ../incremental_refill; cargo build --locked --release --bin incremental-refill)
    python3 timing.py old | tee target/new-times
fi
echo "verified refill gate $mode"
