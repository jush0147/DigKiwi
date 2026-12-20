#!/usr/bin/env bash
# Run from a checkout with Node >=22.12 and Python >=3.10.
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONOPTIMIZE
out=${1:-$(mktemp -d)}
mkdir -p "$out"
echo "Writing evidence under $out"
python3 blocks.py > "$out/geo.json"
node reach.mjs "$out/geo.json" > "$out/reach.json"
python3 run.py "$out"
node check.mjs "$out" > "$out/check.json"
cat "$out/check.json"
for file in minimum.tsv summary.json example.jsonl check.json; do
  cmp "$out/$file" "data/$file"
done
cmp <(gzip -dc "$out/policy.json.gz") <(gzip -dc data/policy.json.gz)
echo 'Matched all five certificates.'
