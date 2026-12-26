#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
mode=${1:-archive}
case "$mode" in
    full|examples) cargo build --release --target-dir target --locked ;;
    archive) ;;
    *) echo 'Usage: bash check.sh [archive|examples|full]' >&2; exit 2 ;;
esac
python3 roots.py >target/roots
compare_xz() {
    xz -dc "evidence/$1.xz" | cmp - "target/$1"
}
compare() {
    cmp "evidence/$1" "target/$1"
}
if [[ "$mode" != archive ]];then
    python3 certify.py >target/proof
    compare proof
    compare starts
    compare_xz replay
    echo "Witnesses and upper bounds checked."
    if [[ "$mode" == examples ]]; then exit 0; fi
fi
if [[ "$mode" == full ]];then
    time bash batch.sh roots table
    compare_xz table
    time bash batch.sh roots rescues rescue
    python3 verify_c.py >target/rescue-log
    compare rescue-log
else
    xz -dc evidence/table.xz >target/table
fi
time python3 decision.py >target/counts
compare_xz counts
python3 analysis.py >target/stats
compare stats
compare points.csv
time python3 front.py >target/frontlog
compare frontlog
compare_xz frontier
python3 bounds.py >target/boundlog
compare boundlog
python3 stair.py >target/blocklog
compare blocklog
compare_xz blocks.csv
echo 'Old and new scores, decisions, frontiers and bounds checked.'
