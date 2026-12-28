#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'import sys, numpy; sys.exit(not __debug__)'
mkdir -p target
cargo build --release --locked
python3 ../one_spare/inputs.py >target/input
xz -dc ../one_spare/evidence/input.xz | cmp - target/input
case ${1:-normal} in
    saved) xz -dc evidence/rows.xz >target/rows ;;
    normal|deep)
        args=()
        if [[ ${1:-} == deep ]]; then args=(audit); fi
        split -n l/4 -d target/input target/chunk
        pids=()
        for j in 00 01 02 03; do
            target/release/third-handoff "${args[@]}" <"target/chunk$j" >"target/raw$j" &
            pids+=("$!")
        done
        for pid in "${pids[@]}"; do wait "$pid"; done
        cat target/raw0[0-3] >target/rows
        xz -dc evidence/rows.xz | cmp - target/rows
        echo 'All third-hole suffix masks match.'
        ;;
    *) exit 2 ;;
esac
python3 values.py >target/report &
v=$!
python3 cells.py >target/classes &
c=$!
(
    python3 diagonal.py >target/diagonal
    python3 reflect.py >target/mirror
    python3 reflected_check.py >target/reflect_check
) &
stress=$!
python3 direct.py >target/direct
python3 example.py >target/example
python3 options.py >target/options
python3 certificate.py >target/cert
wait "$c"
python3 timing.py >target/times &
t=$!
python3 conditional.py >target/sizes
wait "$v"
python3 frontier.py >target/fstats &
f=$!
wait "$t"
python3 audit.py >target/check
wait "$f"
wait "$stress"
python3 side.py >target/side
for file in report values.csv fstats classes sizes times check direct example options policies clashes cert frontiers diagonal blocked mirror reflect_check side obstruction; do
    cmp "evidence/$file" "target/$file"
done
for file in triples contexts staged rules scripts options_scripts reflected reflected_keys reflected_scripts bits; do
    xz -dc "evidence/$file.xz" | cmp - "target/$file"
done
echo 'All objective frontiers, coordinate rules, certificates and key replays match.'
