#!/usr/bin/env bash
set -euo pipefail
C=research/continuation_cost
b=${1:?supply a new output path}
mode=${2:-audit}
[[ ! -e "$b" ]] || { echo "Use a fresh output path" >&2; exit 2; }
case "$mode" in proof|audit|games|all) ;; *) exit 2 ;; esac
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'assert __debug__'
compare() {
    local expected=$1 actual=$2
    if [[ $expected == *.gz ]];then
        gzip -t "$expected" "$actual"
        cmp <(gzip -dc "$expected") <(gzip -dc "$actual")
    else
        cmp "$expected" "$actual"
    fi
}
bash "$C/compile.sh" "$b"
bash research/delay/build.sh "$b/reg"
python3 research/deadline_cost/regression.py "$b/reg"
python3 -u "$C/obstructions.py" "$b" "$b/proof"
for f in "$C"/proof/*;do compare "$f" "$b/proof/${f##*/}";done
if [[ $mode == proof ]];then echo "Finite checks match."; exit 0;fi
run=audit
if [[ $mode == games || $mode == all ]];then
    bash "$C/build.sh" "$b"
    run=repeat
fi
python3 -u "$C/compare_forks.py" "$run" "$b" "$C/blind" "$b/blind"
for f in "$C"/blind/{events.gz,per_*.csv,trial.json,games.csv,audit.json,verified.json,forks/*.gz};do
    compare "$f" "$b/${f#"$C"/}"
done
mkdir -p "$b/data"
if [[ $mode == all ]];then
    python3 "$C/repair.py" "$b" "$b/data/stored"
    python3 "$C/rank.py" "$b" "$b/data" play
    python3 "$C/fork_menus.py" "$b" "$b/data" play
else
    cp -r "$C"/data/{stored,ranked,other} "$b/data/"
    python3 "$C/rank.py" "$b" "$b/data"
    python3 "$C/fork_menus.py" "$b" "$b/data"
fi
python3 "$C/trigger.py" "$b"
python3 "$C/verify_forks.py" "$b/data"
python3 "$C/paired_forks.py" "$b/data"
for f in "$C"/data/* "$C"/data/*/*;do
    if [[ -f $f ]];then compare "$f" "$b/${f#"$C"/}";fi
done
python3 "$C/pace.py" "$b"
compare "$C/pace.csv" "$b/pace.csv"
compare "$C/curve.svg" "$b/curve.svg"
mkdir -p "$b/extra"
bash "$C/rescue.sh" "$b" "$b/extra"
if [[ $mode == all ]];then
    bash research/delay/build.sh "$b/end" host
    python3 "$C/longer.py" "$b/end" "$b/extra" play
else
    cp -r "$C/extra/ends" "$b/extra/"
    python3 "$C/longer.py" "$b" "$b/extra"
fi
for f in "$C"/extra/* "$C"/extra/ends/*;do
    if [[ -f $f ]];then compare "$f" "$b/${f#"$C"/}";fi
done
echo "Verified finite certificates, both replay checks and all paired tables."
