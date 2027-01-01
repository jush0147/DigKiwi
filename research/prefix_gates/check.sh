#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
d=$(mktemp -d)
echo "Working directory $d"
mkdir "$d/results"
case "${1:-audit}" in
  full)
    (cd ../.. && bash research/late_branch/build.sh "$d/bin" &&
        python3 research/prefix_gates/trials.py repeat "$d/bin/digkiwi-play") ;;
  replay) (cd ../.. && python3 research/prefix_gates/trials.py audit) ;;
  audit) ;;
  *) echo 'usage: check.sh [audit|replay|full]' >&2; exit 2 ;;
esac
python3 report.py "$d/results" > "$d/results/summary.json"
pids=()
for shard in 0 1 2 3; do
    (node keys.mjs "$shard" >"$d/keys.$shard"
     node ranges.mjs "$shard" >"$d/ranges.$shard") &
    pids+=("$!")
done
for pid in "${pids[@]}";do wait "$pid";done
cat "$d"/ranges.? > "$d/results/ranges.jsonl"
python3 ties.py "$d/results" > "$d/results/ties.json"
python3 verify_keys.py "$d"/keys.? > "$d/results/check.json"
cat "$d"/keys.? | cmp - <(gzip -cd results/keys.jsonl.gz)
node conflicts.mjs > "$d/results/conflicts.jsonl"
node pair.mjs > "$d/results/pair.json"
python3 relax.py > "$d/results/relax.json"
python3 figure.py "$d/results" > "$d/results/choice.svg"
for f in results/*.json results/*.csv results/*.jsonl results/*.svg;do cmp "$f" "$d/$f";done
echo 'Checked all draws, scores, alternative continuations and inputs'
