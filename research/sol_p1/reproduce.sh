#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
for seed in 13718432007 13462831001 13462831112; do
    python3 meter.py certificates.py "$seed"
done
python3 meter.py archive.py
for seed in 13762741001 13718432008; do
    python3 meter.py conflict.py "$seed"
done
python3 meter.py recover.py
for seed in 13718432007 13462831001 13462831112 13762741001 13718432008; do
    python3 meter.py verify.py "$seed"
done
python3 meter.py verify.py
python3 meter.py index.py
