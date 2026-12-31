#!/bin/bash
cd "$(dirname "$0")"
while pgrep -x search_batch.sh >/dev/null; do sleep 15; done
export STEPS=4000000
while read -r a; do f=results/rank_${a// /_}.csv; [ -s $f ] || { python3 rank.py $a > $f.part 2>>results/rank.log && mv $f.part $f; }; done <<'L'
4 3 1 1 free
4 3 2 1 free
4 4 1 1 free
4 4 2 1 free
5 3 1 1 free
5 3 2 1 free
6 3 1 1 free
4 4 2 1 bag
4 3 2 2 free
6 3 2 1 free
5 4 1 1 free
L
while read -r a; do f=results/horizon_${a// /_}.csv; [ -s $f ] || { python3 horizon.py $a 0,1,2,3,4,5,6,8 > $f.part 2>>results/rank.log && mv $f.part $f; }; done <<'L'
4 3 1 1 free
4 4 1 1 free
5 3 1 1 free
5 4 1 1 free
6 3 1 1 free
4 3 2 1 free
4 4 2 1 free
5 3 2 1 free
6 3 2 1 free
4 4 2 2 free
4 4 1 1 bag
L
