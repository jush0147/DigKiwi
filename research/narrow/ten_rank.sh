#!/bin/bash
# ten_rank.sh PLAYER FIRST LAST : six pieces searched, each last board known only by R numbers (files of anchors.py in ten_rank/), then
# the averages of ten.sh again with four times as many settings, to see whether chance in the averages made the loss.
cd "$(dirname "$0")"; P=$1
one() { p=$1 a=$2 s=$3; grep -q "^6,$a,$s," results/ten_rank.csv 2>/dev/null && return
  case $a in all) export JUDGE=6:all;; r*) export JUDGE=6:all JUDGE_RANK=ten_rank:${a#r};; *x4) export JUDGE=6:${a%x4} JUDGE_MANY=4;; esac
  r=$($p --strategy wide_v2 --leaf --samples 1 --threads 1 --seed $s | tail -1)
  echo "6,$a,$s,$(echo "$r" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["status"], r["pieces"], r["cleared"], sep=",")')" >> results/ten_rank.csv; }
export -f one
{ for s in $(seq $2 $3); do for a in all r1 r3 r6 r11 r21 r41; do echo $P $a $s; done; done; for s in $(seq $2 $3); do for a in h1x4 h0x4 -4x4; do echo $P $a $s; done; done; } | xargs -P 4 -L 1 bash -c 'one "$@"' _
