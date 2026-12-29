#!/bin/bash
# From repository root. The scratch path must be outside the work tree.
set -euo pipefail
k=research/visible_cost
mkdir -p "$1"
b=$(mktemp -d "$(realpath "$1")/visible-XXXXXX")
mode=${2:-audit}
case "$mode" in
  audit|repeat) ;;
  *) exit 2 ;;
esac
bash "$k/build.sh" "$b"
python3 -B "$k/small.py" "$b/price" | cmp - "$k/results/small.txt"
if [[ $mode = repeat ]];then
  python3 -B "$k/run_panel.py" repeat "$b" "$b/repeat"
else
  python3 -B "$k/run_panel.py" audit "$b"
fi
python3 -B "$k/measure.py" "$b/results"
python3 -B "$k/continuation.py" "$b" "$b/results"
for f in games.csv steps.csv summary.json continuation.csv continuation.json;do
  cmp "$b/results/$f" "$k/results/$f"
done
node "$k/envelopes.mjs" "$k/blind" > "$b/results/envelopes.json"
cmp "$b/results/envelopes.json" "$k/results/envelopes.json"
python3 -B "$k/verify_routes.py" "$b/results/envelopes.json" | cmp - "$k/results/envelope_check.json"
node "$k/contact.mjs" "$k/blind" | cmp - "$k/results/contact.json"
echo "Verified $mode in $b"
