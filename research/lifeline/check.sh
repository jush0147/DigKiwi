#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
d=$(mktemp -d)
echo "Rebuilding in $d"
compare() { cmp "results/$1" "$d/$1"; }
base() {
  python3 -B archive.py > "$d/source.json"
  compare source.json
  node replay.mjs > "$d/160.tsv"
  compare 160.tsv
  node cases.mjs > "$d/cases.json"
  compare cases.json
}
tables() {
  node panel.mjs > "$d/panel.jsonl"
  compare panel.jsonl
  node compressed.mjs > "$d/all.jsonl"
  compare all.jsonl
}
upper() {
  g++ -O3 -march=native -std=c++17 unrestricted.cpp -o "$d/ref"
  python3 -B reference.py Wide147 Wide148 Wide149 Wide150 Flux150 Panel55183 Panel33176 \
    actual147 actual146 actual145 actual144 actual143 actual142 | "$d/ref" > "$d/relaxed.txt"
  compare relaxed.txt
}
queries() {
  node wide.mjs "$1" > "$d/wide.json"
  gzip -dc results/wide.json.gz | cmp - "$d/wide.json"
  gzip -n -c "$d/wide.json" > "$d/wide.json.gz"
}
base
case ${1:-audit} in
  audit)
    for name in relaxed.txt panel.jsonl all.jsonl wide.json.gz; do cp "results/$name" "$d/"; done
    ;;
  rebuild)
    host=${2:?provide an absolute switch-host path}
    tables & p=$!
    upper & q=$!
    queries "$host"
    wait "$p"
    wait "$q"
    ;;
  *) echo 'Usage: bash check.sh [audit | rebuild /path/to/switch-host]' >&2; exit 2;;
esac
python3 -B proof.py "$d" > "$d/proof.json"
compare proof.json
python3 -B replay_check.py "$d" > "$d/replay.json"
compare replay.json
python3 -B analysis.py "$d" > "$d/summary.json"
compare summary.json
python3 -B figure.py "$d" > "$d/bag.svg"
compare bag.svg
echo 'Verified'
