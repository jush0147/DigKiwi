#!/usr/bin/env bash
set -euo pipefail
# Run from repository root. PYTHONPATH must include the replay reconstructor.
b=$1
k=research/exit_map
s=$k/blind
mode=${2:-audit}
mkdir -p "$b"
d=$(mktemp -d "$b/check-XXXXXX")
case "$mode" in
  repeat) bash "$k/build.sh" "$b" ;;
  audit) ;;
  *) exit 2 ;;
esac
python3 -B "$k/exit_trial.py" "$mode" "$b" "$d"
node "$k/frontier.mjs" "$s" "$d"
node "$k/handoff.mjs" "$s" "$d"
node "$k/robust.mjs" "$s" "$d"
python3 "$k/diagram.py" "$d"
for item in families.jsonl examples.json covers.svg audit.json fork_audit.json games.csv frontier.jsonl handoff.jsonl; do
  cmp "$s/$item" "$d/$item"
done
# Use the registered clock samples to compare all published tables byte-for-byte.
mv "$d/us.json" "$d/repeated_us.json"
cp "$s/us.json" "$d/us.json"
python3 "$k/summarize.py" "$s" "$d"
cmp "$s/paired.csv" "$d/paired.csv"
cmp "$s/report.json" "$d/report.json"
echo "Matched results. New timings live in $d/repeated_us.json"
