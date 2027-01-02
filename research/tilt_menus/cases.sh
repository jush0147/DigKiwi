#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
d=${1:?scratch}
mkdir -p "$d"
g++ -O3 -std=c++17 ../lifeline/unrestricted.cpp -o "$d/upper"
certify() {
    local name="$d/ex$2"
    node ../spare_reveal/example.mjs "$@" >"$name.json"
    python3 ../cover_stop/outer.py emit "$name.json" | "$d/upper" >"$name.raw"
    python3 ../cover_stop/outer.py check "$name.json" "$name.raw" | gzip -n >"$name.json.gz"
}
certify after_success 5 92
certify cover_stop 79 14
certify third_hole 56 38
