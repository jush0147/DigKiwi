#!/bin/bash
# Only target/ref contains modified historical solver sources.
set -euo pipefail
cd "$(dirname "$0")"
bash quick.sh
cp target/ref/research/second_hole/target/release/second-hole target/original-bfs
bash rebuild.sh
bash first.sh
bash prefix.sh
bash audits.sh
bash second.sh
bash triggered.sh
bash more.sh
bash certificates.sh
python3 original.py target/original-bfs >target/original
cmp corrected/original.txt target/original
python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
cargo build --release --locked --target-dir target
target/release/early-menu exact <target/roots >target/fixed
target/release/early-menu bound <target/roots >target/interval
python3 results.py >target/diff
cmp corrected/delta.txt target/diff
echo 'Corrections and cross-checks reproduced.'
