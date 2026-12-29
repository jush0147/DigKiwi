#!/bin/bash
set -euo pipefail
k=research/exit_control
mkdir -p "$1"
b=$(mktemp -d "$(realpath "$1")/audit-XXXXXX")
mode=${2:-audit}
function run_exit_check() { python3 -B "$k/$1.py" "${@:2}"; }
case "$mode" in
  audit) run_exit_check register_exits audit "$b" ;;
  repeat)
    bash "$k/build.sh" "$b"
    bash "$k/switch_build.sh" "$b"
    run_exit_check register_exits repeat "$b" "$b/repeat"
    run_exit_check switches repeat "$b"
    ;;
  *) exit 2 ;;
esac
run_exit_check outcomes "$b/results"
run_exit_check certificates "$b/results"
run_exit_check edge_report "$b/results"
run_exit_check packing > "$b/results/packing.json"
run_exit_check packing_check > "$b/results/packing_check.json"
for f in "$k"/results/*;do cmp "$b/results/$(basename "$f")" "$f";done
echo "Verified $mode in $b"
