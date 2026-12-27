#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONOPTIMIZE
export PYTHONHASHSEED=0
mode=${1:-all}
case "$mode" in all|quick|bench) ;; *) echo 'bash check.sh [all|quick|bench]' >&2; exit 2;; esac
cargo build --release --locked
bash inputs.sh
compare() {
    xz -dc "evidence/$1.xz" | cmp - "target/$1"
}
compute() {
    local name=$1
    shift
    "$@" >"target/$name" 2>"target/$name.ns" || { tail -20 "target/$name.ns" >&2; return 1; }
}
run_search() {
    local source=$1 output=$2 option=$3
    compute "$output" target/release/lazy-exits "$option" <"target/$source"
    compare "$output"
}
run_search all lazy lazy
compute solutions python3 solve.py all lazy
compare solutions
python3 probe.py >target/probe
compare probe
run_search probe pgraph lazy
compute psolutions python3 solve.py probe pgraph
compare psolutions
python3 exceptions_list.py >target/picks
compare picks
echo "Both input series, solutions and exception selection match."
# Nothing in the solver above reads the old outputs.
if [[ "$mode" == quick ]]; then
    for name in full pexact; do xz -dc "evidence/$name.xz" >"target/$name"; done
else
    compute pexact target/release/reference <target/picks
    compare pexact
    run_search all full full
fi
python3 replay_all.py >target/replaylog &
p1=$!
python3 audit.py >target/auditlog &
p2=$!
python3 sweep.py >target/sweeplog
compare sweep
compare profiles
python3 verify_sweep.py >target/recutlog
wait "$p1"
wait "$p2"
compare example
for f in auditlog replaylog sweeplog recutlog; do
    cmp "target/$f" "evidence/$f"
done
cat target/replaylog target/recutlog
echo "All deterministic checks passed."
if [[ "$mode" == bench ]]; then
    compute direct target/release/lazy-exits direct <target/all
    compute ref target/release/reference <target/all
    xz -dc ../exit_choice/evidence/{input.result,v.result}.xz | cmp - target/ref
    python3 stats.py measure
fi
