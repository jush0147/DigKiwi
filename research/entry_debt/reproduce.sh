#!/usr/bin/env bash
set -euo pipefail
E=research/entry_debt
b=${1:?use a new output path}
mode=${2:-audit}
[[ ! -e "$b" ]] || { echo "Use a fresh output directory" >&2;exit 2; }
case "$mode" in audit|games|history) ;; *) exit 2;;esac
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'assert __debug__'
check() {
    local f
    for f in "$@";do
        local a="$b/${f#"$E"/}"
        if [[ $a == *.gz ]];then
            gzip -t "$a" "$f"
            cmp <(gzip -dc "$a") <(gzip -dc "$f")
        else
            cmp "$a" "$f"
        fi
    done
}
bash "$E/build.sh" "$b" "$mode"
bash research/delay/build.sh "$b/reg"
python3 research/deadline_cost/regression.py "$b/reg"
if [[ $mode == history ]];then
    mkdir -p "$b/history"
    bash "$E/past.sh" "$b"
    python3 -u "$E/history_debt.py" delayed "$b" "$b/history"
    python3 -u "$E/history_debt.py" chunks "$b" "$b/raw"
    python3 -u "$E/debt_table.py" "$b/raw" "$b/history"
    check "$E"/history/*
    echo 'Matched all historical conditional tables and certificates.'
    exit 0
fi
run=audit
if [[ $mode == games ]];then run=repeat;fi
python3 -u "$E/entry_starts.py" "$run" "$b" "$E/blind" "$b/blind"
check "$E"/blind/{audit.json,games.csv,keys.gz,events.gz,policies.gz,release.csv,stats.json}
python3 "$E/release.py" "$b" "$b/dev"
check "$E"/dev/*
echo 'Matched both release studies.'
g++ -O3 -Wall -Wextra -march=native -std=c++20 -iquote "$b" -Iresearch/rejoin "$E/separate.cpp" -o "$b/separate"
python3 "$E/cases9.py" "$b" "$b"
python3 "$E/drawing.py" "$b"
check "$E/cases.json" "$E/decision.svg"
echo "Matched both examples."
