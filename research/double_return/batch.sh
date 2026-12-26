#!/bin/bash
set -euo pipefail
name=$1
mode=$2
limit=${3:-2}
dest=target/$(basename "$name")."$mode$limit"
mkdir -p "$dest"
split -n l/4 -d "$name" "$dest/in"
printf '%s\n' "$dest"/in?? |xargs -P4 -I{} bash -c 'target/release/double-return "$2" "$3" <"$1" >"$1.out"' _ {} "$mode" "$limit"
cat "$dest"/in??.out
