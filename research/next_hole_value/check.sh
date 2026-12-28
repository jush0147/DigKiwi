#!/usr/bin/env bash
# Run at repository root. All saved evidence stays read-only.
set -euo pipefail
d=research/next_hole_value
node "$d"/extend.mjs
python3 "$d"/value.py
python3 "$d"/survey.py
node "$d"/bellman.mjs
node "$d"/bellman.mjs --query < "$d"/sample.json | cmp - "$d"/evidence/example.json
python3 "$d"/policy.py
node "$d"/replay.mjs
node "$d"/replay.mjs --orders
node "$d"/swap.mjs --all
python3 "$d"/orders.py
node "$d"/wall.mjs
python3 "$d"/ties.py
python3 "$d"/figure.py | cmp - "$d"/order.svg
