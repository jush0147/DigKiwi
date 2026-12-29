#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'import sys,numpy; sys.exit(not __debug__)'
mkdir -p target
cargo build --release --locked
verify_xz() {
    xz -dc "evidence/$1.xz" | cmp - "target/$1"
}
python3 inputs.py >target/input
verify_xz input
verify_xz extra
case ${1:-normal} in
    saved)
        for f in rows extra_raw; do xz -dc "evidence/$f.xz" >"target/$f"; done ;;
    deep|normal)
        opts=()
        if [[ ${1:-} == deep ]]; then opts=(audit); fi
        split -d -n l/4 target/input target/chunk
        jobs=()
        for k in 00 01 02 03; do
            target/release/exit-requests "${opts[@]}" <"target/chunk$k" >"target/part$k" &
            jobs+=("$!")
        done
        target/release/exit-requests two "${opts[@]}" <target/extra >target/extra_raw &
        jobs+=("$!")
        for j in "${jobs[@]}";do wait "$j"; done
        cat target/part0[0-3] >target/rows
        verify_xz rows
        verify_xz extra_raw
        echo 'Physical histories and suffix masks match.' ;;
    *) exit 2 ;;
esac
( python3 formula.py >target/report && python3 compile_tables.py >target/clog ) &
a=$!
( python3 case11.py >target/c11 && python3 tri.py >target/tlog ) &
b=$!
python3 forward.py >target/forward
wait "$a"
wait "$b"
python3 compose.py >target/demo
for f in report roots.csv clog forward triangles tlog c11 demo;do cmp "evidence/$f" "target/$f";done
for f in programs keys11 scripts pack;do verify_xz "$f";done
echo 'Composition tables, lower bounds, triangle witnesses and forward checks match.'
