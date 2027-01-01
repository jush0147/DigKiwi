#!/usr/bin/env bash
# Run on a full checkout with the pinned simulator in PYTHONPATH.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
d=$(mktemp -d)
echo "Writing checks to $d"
case "${1:-audit}" in
    audit) python3 panel.py audit "$d" ;;
    repeat) python3 panel.py repeat "${2:?directory with digkiwi-play}" ;;
    full)
        (cd ../.. && RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="$d/build" cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play)
        python3 panel.py repeat "$d/build/release" ;;
    *) echo 'usage: check.sh [audit | repeat BIN_DIR | full]' >&2;exit 2 ;;
esac
python3 report.py "$d" > "$d/summary.json"
node paths.mjs | python3 verify.py > "$d/verify.json"
bash cases.sh "$d"
python3 examples.py "$d" > "$d/examples.json"
python3 figure.py "$d" > "$d/deadline.svg"
python3 exam.py "$d"
node direct.mjs "$d" > "$d/direct.json"
python3 score.py --test
for f in results/*.json results/*.csv results/*.svg results/*.gz;do
    if [ "$f" != results/bench.json ];then cmp "$f" "$d/${f#results/}";fi
done
echo 'All regenerated tables, examples and checks match.'
