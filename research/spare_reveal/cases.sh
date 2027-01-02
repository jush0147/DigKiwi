#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out=${1:?scratch}
mkdir -p "$out"
g++ -O3 -std=c++17 ../lifeline/unrestricted.cpp -o "$out/upper"
certify(){
    local name="$out/ex$2"
    node example.mjs "$@" >"$name.json"
    python3 ../cover_stop/outer.py emit "$name.json" | "$out/upper" >"$name.raw"
    python3 ../cover_stop/outer.py check "$name.json" "$name.raw" | gzip -n >"$name.json.gz"
    if [[ "$2" =~ ^(50|37|11|114|79)$ ]]; then gzip -n -c "$name.json" > "$name.data.gz"; fi
}
certify cover_stop 54 28
certify cover_stop 126 83
certify spare_reveal 84 74
certify exit_map 127 115
certify third_hole 94 113
certify reveal_frontier 38 71
certify reveal_frontier 50 115
certify hidden_price 37 87
certify safe_finish 11 115
certify safe_finish 114 110
certify third_hole 79 52
node example.mjs reveal_frontier 117 85 | gzip -n > "$out/context.json.gz"
