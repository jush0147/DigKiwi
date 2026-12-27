#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
export PYTHONHASHSEED=927
python3 -c 'if not __debug__: raise RuntimeError("need assertions")'
case "${1:-full}" in
  tables|full|discovery) ;;
  *) echo "bash check.sh [tables|full|discovery]" >&2; exit 2 ;;
esac
compare() { cmp "target/$1" "evidence/$1"; }
compare_xz() { xz -dc "evidence/$1.xz" | cmp - "target/$1"; }
python3 history.py >target/histlog
python3 clocks.py >target/clockslog
python3 seam.py >target/seamlog
python3 online.py >target/onlinelog
python3 audit.py >target/auditlog
for f in histlog clockslog seamlog onlinelog auditlog states; do compare "$f"; done
for f in games roots seams stages; do compare_xz "$f"; done
echo "History, deadlines, interval recovery and event tests matched."
if [[ "${1:-full}" == tables ]];then
    xz -dc evidence/paths.xz >target/paths
else
    cargo build --release --locked
    bash solve.sh
    compare_xz paths
fi
python3 pair.py >target/pairlog
python3 geometry.py >target/geomlog
for f in pairlog geomlog; do compare "$f"; done
for f in pairs relaxed; do compare_xz "$f"; done
echo "All dual deadline curves matched."
if [[ "${1:-full}" == tables ]];then exit 0;fi
python3 replay.py >target/replaylog
python3 twins.py >target/twinslog
python3 certify.py >target/certlog
python3 split.py >target/splitlog
for f in replaylog twinslog certlog splitlog; do compare "$f"; done
for f in audit replays twins certs split; do compare_xz "$f"; done
echo "All positive prefixes, counterexamples, complete trajectories and forks replayed."
if [[ "${1:-full}" == discovery ]];then
    python3 variant.py >target/varlog
    compare varlog
    compare_xz variants
    target/release/swap >target/swaplog
    compare swaplog
    echo "Falsification search and unsuccessful alternate prefix attempts matched."
fi
