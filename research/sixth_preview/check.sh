#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
mode=${1:-saved}
case "$mode" in saved|proof|deep) ;; *) exit 2;; esac
mkdir -p target
python3 -c 'import sys; sys.exit(not __debug__)'
fetch_one() { xz -dc "evidence/$1.xz" >"target/$1"; }
compare_one() { xz -dc "evidence/$1.xz" | cmp - "target/$1"; }
if [[ $mode == deep ]]; then
    sha=f898e2bc54ab4acbfcb910078d1b4598eff51830
    git cat-file -e "$sha^{commit}" 2>/dev/null || git fetch --no-tags origin "$sha"
    cargo build --release --locked
    solver=target/release/sixth-preview
fi
if [[ $mode != proof ]]; then
    xz -dc ../one_pause/evidence/states.xz >target/all
    xz -dc ../one_pause/evidence/packed.xz >target/prev
    python3 prepare.py >target/samples
    cmp target/samples evidence/samples
    if [[ $mode == deep ]]; then
        run_table() {
            "$solver" <"target/$1" >"target/$2"
            compare_one "$2"
            echo "OK $2"
        }
        run_table rest r2 & a=$!
        run_table shuffle cases & b=$!
        run_table input routes
        run_table unrestricted u7
        run_table extra extra-out
        wait "$a"
        wait "$b"
        pids=()
        for i in 0 1 2 3; do
            awk -v i="$i" '(NR-1)%4==i' target/input | "$solver" slow >"target/check.$i" &
            pids+=("$!")
        done
        for pid in "${pids[@]}"; do wait "$pid"; done
        python3 examples.py
        target/release/witness <target/witness-input >target/witness-output
        python3 examples.py replay >target/replaylog
        for item in witness-input witness-output replaylog; do cmp "target/$item" "evidence/$item"; done
        compare_one replays
        compare_one native
    else
        for name in routes r2 cases u7 extra-out; do fetch_one "$name"; done
    fi
    python3 values.py >target/work
    if [[ $mode == deep ]]; then
        python3 summary.py verify >target/result
    else
        python3 summary.py >target/result
    fi
    python3 codebook.py >target/books
    for item in work result books conflicts; do cmp "target/$item" "evidence/$item"; done
    compare_one profiles
    compare_one matrix
fi
if [[ $mode != deep ]]; then
    cp evidence/witness-input evidence/witness-output target/
    fetch_one replays
    fetch_one native
fi
python3 proof.py >target/certificate
cmp target/certificate evidence/certificate
echo "OK $mode"
