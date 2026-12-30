#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
export PYTHONDONTWRITEBYTECODE=1
mode=${1:-saved}
case $mode in saved|deep|bench) ;; *) exit 2;; esac
python3 -c 'import sys; sys.exit(not __debug__)'
files="states d2 cert packed paths replays native"
if [[ $mode == deep ]]; then
    sha=f898e2bc54ab4acbfcb910078d1b4598eff51830
    git cat-file -e "$sha^{commit}" 2>/dev/null || git fetch --no-tags origin "$sha"
    python3 observations.py
else
    for item in $files; do xz -dc "evidence/$item.xz" >"target/$item"; done
fi
if [[ $mode != saved ]]; then
    cargo build --release --locked
    bin=target/release/one-pause
    if [[ $mode == bench ]]; then python3 bench.py; exit; fi
    "$bin" <target/states >target/d2
    for phase in packed scalar cold audit paths engine; do
        echo "$phase"
        "$bin" "$phase" <target/states >"target/$phase"
    done
    cmp target/packed target/audit
    cmp target/paths target/engine
    python3 compare.py >target/scans
    cmp target/scans evidence/scans
    python3 projection.py >target/counts
    cmp target/counts evidence/counts
    python3 parking.py >target/examples
    cmp target/examples evidence/examples
    python3 replay.py >target/playcounts
    cmp target/playcounts evidence/playcounts
    for item in $files; do xz -dc "evidence/$item.xz" | cmp - "target/$item"; done
fi
python3 analyze.py >target/report
cmp target/report evidence/report
cmp target/profiles evidence/profiles
echo "OK $mode"
