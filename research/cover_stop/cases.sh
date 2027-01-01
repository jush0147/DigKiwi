#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out=${1:?scratch}
mkdir -p "$out"
g++ -O3 -std=c++17 ../lifeline/unrestricted.cpp -o "$out/upper"
certify(){
    local name="$out/ex$1"
    node paths.mjs "$1" "$2" >"$name.json"
    python3 outer.py emit "$name.json" | "$out/upper" >"$name.raw"
    python3 outer.py check "$name.json" "$name.raw" | gzip -n >"$name.json.gz"
}
certify 5 103
certify 9 141
certify 49 125
