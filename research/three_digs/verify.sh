#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONOPTIMIZE
export LC_ALL=C
mkdir -p target
tmp="$(mktemp -d target/run.XXXXXXXX)"
out="$tmp/data"
mkdir -p "$out"
echo "Rebuilding in $tmp"
case "$#" in
    0) ;;
    *) echo 'Usage: bash verify.sh' >&2; exit 1 ;;
esac
python3 shapes.py "$tmp/shapes"
g++ -O3 -std=c++17 -Wall -Wextra -pedantic search.cpp -o "$tmp/search"
cargo build --release --locked --bins
# Locate release binaries even if Cargo redirects build outputs.
bin="$(cargo metadata --format-version=1 --no-deps --locked | python3 -c 'import sys,json; print(json.load(sys.stdin)["target_directory"])')/release"
"$bin/audit" >"$out/engine.txt"
for pass in relax low reflect; do
    pids=()
    for i in 0 1 2 3; do
        "$tmp/search" "$tmp/shapes" "$i" 4 "$pass" >"$tmp/$pass$i" 2>"$tmp/$pass$i.log" &
        pids+=("$!")
    done
    for pid in "${pids[@]}"; do wait "$pid"; done
    echo "Completed $pass"
done
pids=()
for i in 0 1 2 3; do
    "$bin/verify" <"$tmp/low$i" >"$tmp/replay$i" &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
cat "$tmp"/replay[0-3] >>"$out/engine.txt"
python3 summary.py "$tmp" "$out"
xz -4 -T1 -c "$tmp/all.txt" >"$out/witnesses.xz"
if [[ -d data ]]; then
    for f in summary.json mirror.csv holes.csv engine.txt; do
        cmp "$out/$f" "data/$f"
    done
    xz -dc data/witnesses.xz | cmp - "$tmp/all.txt"
    echo 'All tables and decoded certificates match.'
fi
