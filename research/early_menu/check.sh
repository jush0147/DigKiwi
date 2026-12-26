#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
case ${1:-archive} in
  full)
    cargo build --locked --release --target-dir target
    python3 ../prep_timing/positions.py ../visible_bridges/fresh.xz ../prep_timing/fresh.xz >target/roots
    target/release/early-menu bound <target/roots >target/interval
    for mode in full prune act; do
      target/release/early-menu "$mode" <target/roots >"target/$mode.bench"
    done
    python3 study.py >target/study-repro ;;
  archive)
    python3 study.py --archive >target/study-repro ;;
  *) echo 'Usage: bash check.sh [full|archive]' >&2; exit 1 ;;
esac
cmp evidence/study.txt target/study-repro
python3 proof.py >target/proof-repro
cmp evidence/proof.txt target/proof-repro
python3 compare.py >target/compare-repro
cmp evidence/compare.txt target/compare-repro
python3 times.py >target/times-repro
cmp evidence/times.txt target/times-repro
python3 times.py --archived-reverse >target/times-reverse
cmp evidence/reverse-times.txt target/times-reverse
echo 'Scores, decisions, intervals and proofs checked.'
