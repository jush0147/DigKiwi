#!/bin/bash
# all.sh SECONDS THREADS   every summary of PLAN.md, in the folder that prep.sh filled; done runs are skipped
H=$(dirname "$(readlink -f "$0")"); touch marks.txt
while read k d s; do grep -q "\"kind\": \"$k\", \"numbers\": $d, \"seed\": $s," marks.txt || python3 $H/fit.py $k $d $1 $s $2 >> marks.txt 2>> errors.txt; done <<E2
board 60 0
answer 160 0
next 160 0
cost 160 0
next 160 1
cost 160 1
next 40 0
cost 40 0
answer 40 0
next 80 0
cost 80 0
answer 80 0
next 20 0
cost 20 0
answer 20 0
board 60 1
E2
