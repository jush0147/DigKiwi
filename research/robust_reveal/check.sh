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
node routes.mjs | tee "$d/routes" | python3 reprice.py "$d" | gzip -n > "$d/scores.jsonl.gz"
cmp "$d/scores.jsonl.gz" results/scores.jsonl.gz
gzip -dc "$d/scores.jsonl.gz" | sed -n "1,811p" | gzip -n | cmp - results/partial.jsonl.gz
python3 report.py "$d" > "$d/summary.json"
bash cases.sh "$d" &
cases=$!
python3 audit.py "$d" < "$d/routes" >"$d/checks.json"
python3 factor.py < "$d/routes" >"$d/factor.json"
wait "$cases"
python3 examples.py "$d" >"$d/examples.json"
python3 figure.py "$d" >"$d/triangle.svg"
python3 openings.py "$d" >"$d/openings.svg"
python3 candidates.py "$d" >"$d/candidates.svg"
python3 scalarize.py "$d" < "$d/routes" >"$d/scalar.json"
python3 tilt.py "$d/scalar.csv" < "$d/routes" | gzip -n >"$d/tilt.json.gz"
for f in results/*;do
    case "$f" in
        results/partial.jsonl.gz|results/bench.csv|results/development.jsonl.gz) continue ;;
    esac
    cmp "$f" "$d/${f#results/}"
done
echo 'All formal data, tables, checks and case certificates match.'
