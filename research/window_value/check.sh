#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p target
python3 -c 'import numpy,sys;sys.exit(not __debug__)'
mode=${1:-saved}
case "$mode" in saved|native|rebuild|price) ;; *) exit 2 ;; esac
check_result() {
    cmp "target/$1" "evidence/$1"
}
xz -dc evidence/menu.xz >target/menu
if [[ $mode == price ]]; then
    rev=27ffef218d9188c2436894e233c2aed8c2d602f7
    git cat-file -e "$rev^{commit}" || git fetch --no-tags origin "$rev"
    mkdir -p target/opus
    dest="$PWD/target/opus"
    (cd ../..; git archive "$rev" Cargo.toml Cargo.lock blockfish-client blockfish-engine block-stacker blockfish.proto models support research/convert/development research/tail_value | tar -x -C "$dest")
    (cd target/opus; cargo build --release --locked -p blockfish --features exit-study --example tastes)
    python3 panel.py price
else
    cp evidence/prices target/
    python3 panel.py
fi
for file in requests pairs prices; do check_result "$file"; done
python3 compare.py >target/comparison
check_result comparison
check_result details
python3 loss.py >target/loss
for file in loss lists necessity; do check_result "$file"; done
python3 necessary.py >target/necessary
check_result necessary
check_result compulsory
python3 conflict.py >target/conflict
check_result conflict
check_result pricing
python3 verify.py >target/verification
check_result verification
python3 ladder.py >target/ladder
check_result ladder
check_result cuts
python3 certify.py >target/certification
check_result certification
if [[ $mode == native || $mode == rebuild ]]; then
    (cd ../terminal_price; cargo build --locked --release)
    if [[ $mode == rebuild ]]; then
        python3 rebuild.py >target/rebuilt-log
        check_result rebuilt-log
        python3 native.py compact >target/native
        xz -dc evidence/keys.xz | cmp - target/keys
    else
        xz -dc evidence/keys.xz >target/keys
        python3 native.py >target/native
    fi
    check_result native
fi
echo "verified window-value $mode"
