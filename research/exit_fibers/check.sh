#!/usr/bin/env bash
# Regenerate results outside this checkout. See METHOD.md for dependencies.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
d=$(mktemp -d)
echo "Writing checks to $d"
case "${1:-audit}" in
    audit) ;;
    replay) python3 register_signal.py audit "$d" ;;
    full)
        (cd ../.. && RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="$d/build" cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play)
        python3 register_signal.py repeat "$d/build/release" ;;
    *) echo 'usage: check.sh [audit | replay | full]' >&2;exit 2 ;;
esac
python3 readout.py "$d" > "$d/summary.json"
python3 recover.py "$d" > "$d/recover.json"
bash cases.sh "$d"
python3 construction.py "$d" 94 115 > "$d/construction.json"
node conflicts.mjs > "$d/conflicts.json"
python3 certificates.py "$d" > "$d/certificates.json"
python3 figures.py "$d"
for f in results/*.json results/*.csv results/*.svg results/*.gz;do cmp "$f" "$d/${f#results/}";done
echo 'All stored tables, examples and checks match.'
