#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
python3 -c 'if not __debug__: raise RuntimeError("need assertions")'
if [[ ${1:-full} != full && ${1:-full} != quick ]];then echo 'bash check.sh [quick|full]'; exit 2;fi
export PYTHONHASHSEED=0
check_data(){ xz -dc "evidence/$1.xz" | cmp - "target/$1"; }
stage(){ python3 "$1.py" > "target/${2:-$1}log"; cmp "target/${2:-$1}log" "evidence/${2:-$1}log"; }
cargo build --release --locked
stage roots
check_data roots
bash bulk.sh curve
check_data curve
echo "Boundary data and projection bounds matched."
if [[ ${1:-full} == full ]];then
    bash bulk.sh work
    check_data work
    echo "Recomputed full, two-row, one-row, unpruned searches."
else
    xz -dc evidence/work.xz >target/work
    echo "Read the archived comparison runs."
fi
stage cubes
check_data cubes
stage find matches
check_data matches
stage end
check_data end
stage ground
check_data ground
stage case
check_data case
stage audit
echo "Certificates, endgame profiles, geometric checks and native replays matched."
