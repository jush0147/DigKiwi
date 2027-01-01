#!/usr/bin/env bash
# Run from this study directory.
set -euo pipefail
out=${1:?scratch}
mkdir -p "$out"
g++ -O3 -std=c++17 ../lifeline/unrestricted.cpp -o "$out/upper"
verify_board(){
    local d="$1" i="$2" t="$3" name="$out/ex$2"
    node detail.mjs "$d" "$i" "$t" "${4:-}" >"$name.json"
    python3 outer.py emit "$name.json" | "$out/upper" >"$name.raw"
    python3 outer.py check "$name.json" "$name.raw" | gzip -n >"$name.json.gz"
}
verify_board hidden_price 37 86
verify_board safe_finish 73 114
verify_board exit_fibers 2 148
verify_board exit_fibers 13 13
verify_board exit_fibers 83 101
verify_board exit_fibers 107 76
verify_board exit_fibers 110 81
verify_board safe_finish 94 56 5870
verify_board safe_finish 115 67 1483
