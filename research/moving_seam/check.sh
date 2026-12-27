#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONOPTIMIZE
export PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1
case ${1:-full} in full|quick) ;; *) echo 'bash check.sh [quick]' >&2; exit 2;; esac
cargo build --locked --release
python3 roots_mid.py
bash graph.sh
if [[ ${1:-full} == full ]]; then
    python3 native.py >target/native &
    native=$!
fi
python3 study.py >target/analysis
python3 strong.py >target/strong &
strong=$!
python3 signals.py >target/codes &
signals=$!
python3 posterior.py >target/posterior &
posterior=$!
wait "$strong"
python3 milp.py >target/milp &
milp=$!
python3 replay_all.py >target/replay &
replay=$!
python3 universal.py >target/universal
wait "$signals"
python3 pairs.py >target/conflicts
python3 ties.py >target/tieslog
python3 report.py --local >target/report
wait "$replay"
wait "$posterior"
wait "$milp"
for name in input input.graph analysis strong signals pairs families examples; do
    xz -dc "evidence/$name.xz" | cmp - "target/$name"
done
for name in report universal codes tieslog conflicts replay posterior milp; do
    cmp "evidence/$name" "target/$name"
done
if [[ ${1:-full} == full ]]; then
    wait "$native"
    cmp evidence/native target/native
fi
echo "Evidence matches (${1:-full})."
