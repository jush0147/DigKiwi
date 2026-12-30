#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'import numpy,sys;sys.exit(not __debug__)'
mode=${1:-saved}
case "$mode" in saved|replay|full|deep) ;; *) exit 2;; esac
mkdir -p target
compare_file() {
    cmp "evidence/$1" "target/$1"
}
compare_xz() {
    xz -dc "evidence/$1.xz" | cmp - "target/$1"
}
xz -dc ../refill_composition/evidence/data.xz >target/data
xz -dc ../incremental_refill/evidence/warm.xz >target/warm
if [[ $mode != saved ]]; then
    cargo build --locked --release
fi
if [[ $mode == full || $mode == deep ]]; then
    target/release/terminal-price <target/data >target/table
    python3 tree.py >target/summary
    compare_file summary
    python3 next.py >target/nextsummary
    compare_file nextsummary
    sha256sum -c evidence/raw.sha256
    if [[ $mode == deep ]]; then
        target/release/terminal-price cold <target/data >target/cold
        cmp target/table target/cold
        head -16 target/data | target/release/terminal-price audit >target/sample
        head -16 target/table | cmp - target/sample
        target/release/next audit <target/questions >target/move-test
        cmp target/moves target/move-test
    fi
    python3 separate.py >target/separation
    compare_file profiles
    python3 compact.py save
    compare_xz compact
else
    cp evidence/profiles target/profiles
    xz -dc evidence/compact.xz >target/compact
    python3 compact.py
    python3 separate.py cached >target/separation
fi
compare_file separation
python3 overlap.py >target/overlap
compare_file overlap
compare_file inventory
compare_xz window
python3 delay.py >target/delay
compare_file delay
python3 fixed.py >target/fixed
compare_file fixed
python3 preserve.py >target/preserve
compare_file preserve
python3 priority.py >target/priority
compare_file priority
if [[ $mode == full || $mode == deep ]]; then
    python3 routes.py >target/route-log
    compare_file route-log
    compare_xz routes
else
    xz -dc evidence/routes.xz >target/routes
fi
if [[ $mode != saved ]]; then
    python3 recheck.py >target/replay-all
    compare_file replay-all
    python3 hybrid.py >target/hybrid
    compare_file hybrid
else
    python3 recheck.py cached >target/checked
    sed -E 's/ [0-9]+$/ 0/' evidence/replay-all | cmp - target/checked
fi
echo "verified terminal-price $mode"
