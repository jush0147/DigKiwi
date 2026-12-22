#!/bin/bash
set -euo pipefail
input=$1
mode=${2:-relative}
dir=target/$(basename "$input")."$mode"
mkdir -p "$dir"
split -n l/4 -d "$input" "$dir/part"
printf '%s\n' "$dir"/part?? | xargs -P4 -I{} bash -c 'target/release/timing "$2" < "$1" > "$1.out"' _ '{}' "$mode"
cat "$dir"/part??.out
