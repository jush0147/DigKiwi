#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'import numpy,sys;sys.exit(not __debug__)'
mode=${1:-saved}
case "$mode" in saved|live|normal|deep) ;; *) exit 2;; esac
mkdir -p target
check_xz() {
    xz -dc "evidence/$1.xz" | cmp - "target/$1"
}
xz -dc ../refill_composition/evidence/data.xz >target/data
if [[ $mode != saved ]]; then
    cargo build --release --locked
    python3 online.py live >target/live
    cmp target/live evidence/on
    cmp target/online-log evidence/online-log
    check_xz queries
    if [[ $mode == live ]]; then
        tail -1 target/live
        exit 0
    fi
    bash expand.sh warm
    check_xz warm
    cmp target/warm-log evidence/warm-log
    if [[ $mode == deep ]]; then
        for method in cold audit; do
            bash expand.sh "$method"
            cmp "target/$method" target/warm
            cmp "target/$method-log" "evidence/$method-log"
        done
    fi
    python3 replay_cases.py >target/replays
    cmp target/replays evidence/replays
    check_xz keys
else
    xz -dc evidence/warm.xz >target/warm
    xz -dc evidence/queries.xz >target/queries
    cp evidence/warm-log evidence/online-log target/
fi
if [[ $mode == deep ]]; then
    python3 per_exit.py >target/solo
    cmp target/solo evidence/solo
else
    cp evidence/cold-log evidence/audit-log evidence/solo target/
fi
python3 - <<'PY'
import json
rows=open("target/warm","rb").readlines()
checked=set()
for line in open("target/queries","rb"):
    i=json.loads(line)[0]
    assert i not in checked and rows[i]==line
    checked.add(i)
assert len(rows)==3279 and len(checked)==1217
PY
python3 online.py >target/on
python3 minimum.py >target/minimum
python3 volume.py >target/volume
python3 model.py >target/results
python3 info.py >target/info
python3 envelope.py >target/envelope
python3 lookup.py >target/lookup
for f in on minimum volume results info envelope lookup interface;do
    cmp "target/$f" "evidence/$f"
done
for f in probes leak delay lost;do check_xz "$f"; done
echo "All $mode checks passed."
