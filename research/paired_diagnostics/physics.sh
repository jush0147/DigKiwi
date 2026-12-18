#!/bin/sh
# Extend only the replay horizon of an isolated copy, as in ../pivotal/extended.sh.
set -eu
src=research/bounded_audit/audit_bounded_independent.py
printf '%s  %s\n' 27b413d375b5242be8a1a262591afe57088f7fc80b7d198c9aed602436d1644a "$src" | sha256sum -c -
tmp=$(mktemp -d)
mkdir -p "$tmp/research/check" "$tmp/support/test"
cp support/guideline.json "$tmp/support/"
cp support/test/srs-shape-table.json "$tmp/support/test/"
sed -e 's/supply_ref(161 - idx,/supply_ref(max(0, 161 - idx),/' \
    -e 's/== end\["pieces"\] <= 161/== end["pieces"] <= 1000/' \
    "$src" > "$tmp/research/check/extended_physics.py"
PYTHONPATH="$tmp/research/check:${PYTHONPATH:-}" python3 research/paired_diagnostics/physics.py "$@"
