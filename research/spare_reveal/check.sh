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
node archive.mjs | python3 historical.py "$d/history.csv" >"$d/history.json" &
archive=$!
bash cases.sh "$d" &
cases=$!
node ../cover_stop/paths.mjs | gzip -1 >"$d/forward.gz"
gzip -dc "$d/forward.gz" | python3 forward.py "$d/delay.csv" >"$d/verify.json"
python3 report.py "$d" >"$d/summary.json"
gzip -dc "$d/forward.gz" | python3 symbols.py "$d/maps.csv" >"$d/maps.json"
wait "$archive"
wait "$cases"
gzip -dc "$d/forward.gz" | python3 cliques.py "$d"
python3 examples.py "$d" >"$d/examples.json"
python3 figure.py "$d" >"$d/conflict.svg"
for f in results/*;do
    if [ "$f" != results/bench.csv ];then cmp "$f" "$d/${f#results/}";fi
done
echo 'All regenerated tables, examples and checks match.'
