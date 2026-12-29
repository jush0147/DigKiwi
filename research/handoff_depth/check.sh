#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'import sys; sys.exit(not __debug__)'
mkdir -p target
mode=${1:-saved}
case "$mode" in
    saved)
        for f in states cases table; do xz -dc "evidence/$f.xz" >"target/$f"; done
        ;;
    full|audit)
        cargo build --release --locked
        python3 source.py >target/source
        cmp target/source evidence/source
        target/release/handoff-depth "$mode" <target/states >target/table 2>target/physics
        cmp target/physics evidence/physics
        for f in cases states table; do xz -dc "evidence/$f.xz" | cmp - "target/$f"; done
        python3 direct.py >target/direct
        xz -dc evidence/direct.xz | cmp - target/direct
        head -1 target/direct
        ;;
    *) exit 2;;
esac
python3 cover.py >target/hist
python3 score.py >target/scores
python3 budget.py >target/budgets
python3 balance.py >target/balance
python3 verify.py >target/verification
for f in hist scores budgets balance verification; do cmp "target/$f" "evidence/$f"; done
for f in covers comparisons local frontier; do xz -dc "evidence/$f.xz" | cmp - "target/$f"; done
python3 allocate.py 0 0 7574 >target/selection 2>target/allocation
cmp target/allocation evidence/allocation
cat target/verification target/allocation
tail -1 target/balance
echo "Passed $mode."
