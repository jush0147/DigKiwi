#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
d=$(mktemp -d)
python3 -B columns.py > "$d/columns.json"
python3 -B heights.py > "$d/heights.json"
node access.mjs > "$d/access.json"
python3 -B double.py > "$d/double.json"
node diamond.mjs > "$d/diamond.json"
node check.mjs > "$d/all.json"
python3 -B verify.py "$d/all.json" "$d"
for f in results/*; do cmp "$f" "$d/$(basename "$f")"; done
echo "Verified in $d"
