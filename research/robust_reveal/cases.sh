#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out=${1:?scratch}
mkdir -p "$out"
g++ -O3 -std=c++17 ../lifeline/unrestricted.cpp -o "$out/upper"
certify(){
    local name="$out/ex$2"
    node ../spare_reveal/example.mjs "$@" >"$name.json"
    python3 ../cover_stop/outer.py emit "$name.json" | "$out/upper" >"$name.raw"
    python3 ../cover_stop/outer.py check "$name.json" "$name.raw" | gzip -n >"$name.json.gz"
}
certify spare_reveal 23 20
certify reveal_frontier 99 152
certify exit_fibers 107 73
certify cover_stop 126 83
certify robust_reveal 33 116
certify robust_reveal 13 43
