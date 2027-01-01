#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
d=$(mktemp -d)
echo "Audit artifacts in $d"
mkdir "$d/results"
case "${1:-audit}" in
  full)
    (cd ../.. && bash research/late_branch/build.sh "$d/bin" &&
        python3 research/lost_chances/trials.py repeat "$d/bin/digkiwi-play") ;;
  replay) (cd ../.. && python3 research/lost_chances/trials.py audit) ;;
  audit) ;;
  *) echo 'usage: check.sh [audit|replay|full]' >&2; exit 2 ;;
esac
python3 report.py "$d/results" > "$d/results/summary.json"
python3 sensitivity.py > "$d/results/sensitivity.json"
pids=()
for shard in 0 1 2 3;do
    node --max-old-space-size=3072 audit.mjs "$shard" > "$d/keys.$shard" &
    pids+=("$!")
done
for pid in "${pids[@]}";do wait "$pid";done
cat "$d"/keys.? > "$d/keys"
node extend.mjs > "$d/results/extension.jsonl"
python3 extensions.py "$d/results/extension.jsonl" > "$d/results/extended.json"
python3 second.py "$d/results/extended.json" > "$d/results/second.json"
node fork.mjs > "$d/results/fork.json"
python3 conflict.py "$d/results/fork.json" > "$d/results/conflict.json"
python3 figure.py "$d/results" > "$d/results/choice.svg"
python3 validate.py "$d/keys" > "$d/results/check.json"
gzip -cd results/keys.jsonl.gz | cmp - "$d/keys"
for f in results/*.json results/*.csv results/*.jsonl results/*.svg;do cmp "$f" "$d/$f";done
echo 'Deadline audit passed'
