#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'import numpy,sys;sys.exit(not __debug__)'
mode=${1:-saved}
case "$mode" in saved|replay) ;; *) exit 2;; esac
mkdir -p target
xz -dc ../refill_composition/evidence/data.xz >target/data
xz -dc evidence/warm.xz >target/warm
python3 rounded.py >target/rounded
cmp target/rounded evidence/rounded
python3 mixture.py >target/mixture
cmp target/mixture evidence/mixture
if [[ $mode == replay ]];then
    cargo build --release --locked
    python3 rounded_keys.py >target/rounded-replay
    cmp target/rounded-replay evidence/rounded-replay
    xz -dc evidence/rounded-keys.xz | cmp - target/rounded-keys
fi
echo "Comparison $mode passed."
