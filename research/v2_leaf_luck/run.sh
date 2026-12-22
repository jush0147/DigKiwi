#!/usr/bin/env bash
# run.sh BIN NET: replay the 512 games of #105 and score their luck.
set -euo pipefail
cd "$(dirname "$0")"
export bin=$1 net=$2
seeds=../v2_leaf_eval/blind_seeds_256.txt
one() { echo "$1" | "$bin" "$net" 32 1 "${@:2}"; }
export -f one
xargs -P "${JOBS:-4}" -I{} bash -c 'one {} v2eval_35 ../v2_leaf_eval/v2_eval_full.txt 35' < $seeds > results/v2eval_35.csv
xargs -P "${JOBS:-4}" -I{} bash -c 'one {} wide_v2' < $seeds > results/wide_v2.csv
