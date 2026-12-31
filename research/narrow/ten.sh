#!/bin/bash
# ten.sh PLAYER FIRST LAST DEPTHS : ten columns, the first 88 rows of a 100-row game. The player (main at bdc25a21 with ten.patch,
# cargo build --release --bin digkiwi-play --features decision,block-stacker,convert-study) searches DEPTH pieces with a beam,
# then judges the best 160 boards by the network of the engine, told Hold (h) or not (-) and so many of the coming holes.
cd "$(dirname "$0")"; mkdir -p results; P=$1
one() { p=$1 d=$2 t=$3 s=$4; grep -q "^$d,$t,$s," results/ten.csv 2>/dev/null && return
  r=$(JUDGE=$d:$t $p --strategy wide_v2 --leaf --samples 1 --threads 1 --seed $s | tail -1)
  echo "$d,$t,$s,$(echo "$r" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["status"], r["pieces"], r["cleared"], sep=",")')" >> results/ten.csv; }
export -f one
for d in $4; do for s in $(seq $2 $3); do for t in h4 h1 h0 -4 -0; do echo $P $d $t $s; done; done; done | xargs -P 4 -L 1 bash -c 'one "$@"' _
