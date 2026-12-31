#!/usr/bin/env bash
set -euo pipefail
d=$1
jobs=()
for i in 0 16 32 48; do
    node panel.mjs "$i" "$((i+16))" >"$d/part$i" &
    jobs+=($!)
done
for pid in "${jobs[@]}"; do wait "$pid"; done
cat "$d"/part{0,16,32,48} >"$d/allpanel"
python3 panel_check.py "$d/allpanel" >"$d/panel.json"
