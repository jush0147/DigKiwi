#!/usr/bin/env bash
set -euo pipefail
k=research/return_path
mkdir -p "${1:?scratch directory}"
b=$(mktemp -d "$(realpath "$1")/return-check-XXXXXX")
mode=${2:-audit}
case "$mode" in
   audit) ;;
   tables|repeat)
     bash "$k/build.sh" "$b"
     if [[ $mode == repeat ]]; then
       python3 -B "$k/panel.py" repeat "$b" "$b/replica"
       python3 -B "$k/fork.py" repeat "$b"
       python3 -B "$k/suffix.py" repeat "$b"
     else
       python3 -B "$k/verify_tables.py" "$b/switch-host"
     fi ;;
   *) exit 2 ;;
esac
python3 -B "$k/summarize_return.py" "$b/results"
node "$k/inverse.mjs" "$k/blind" > "$b/results/inverse.json"
python3 -B "$k/persistence.py" "$b/results"
python3 -B "$k/evaluate.py" "$b/results"
python3 -B "$k/guard.py" "$k/guard" > "$b/results/guard.json"
if [[ $mode == repeat ]]; then
  python3 -B "$k/guard.py" "$b/new-clocks" "$b/switch-host" > "$b/new-guard.json"
fi
for f in "$k"/results/*;do cmp "$f" "$b/results/$(basename "$f")";done
echo "Verified $mode in $b"
