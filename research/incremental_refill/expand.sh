#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-warm}
case "$mode" in
  warm|cold|audit) ;;
  *) exit 2;;
esac
bin=target/release/incremental-refill
xz -dc ../refill_composition/evidence/data.xz >target/data
split -d -a 2 -l 832 target/data target/s-
jobs=()
for k in 0 1 2 3; do
    "$bin" "$((k * 832))" "$mode" <"target/s-0$k" >"target/$mode-$k" 2>"target/$mode-log-$k" &
    jobs+=("$!")
done
for j in "${jobs[@]}";do wait "$j"; done
cat target/"$mode"-[0-3] >"target/$mode"
cat target/"$mode"-log-[0-3] >"target/$mode-log"
