#!/bin/bash
# (0 reveals: the lessons are not needed, and the boards do not depend on them)
# prep.sh LIMIT NETS   run in an empty folder; NETS has small.bin and big.bin
set -e; L=$1; N=$2; H=$(dirname "$(readlink -f "$0")"); mkdir -p teach
for i in 1 2 3 4 5; do [ -s teach/a$i.log ] || seq $((100*i+1)) $((100*i+4)) | $L $N/small.bin+$N/big.bin teach $N/small.bin teach/a$i.log 50000 16 0 0.7; echo teach $i $(date +%T); done
python3 $H/logs.py ${PAIRS:-1600000}
echo | $L $N/small.bin+$N/big.bin says exam.log; echo | $L $N/small.bin+$N/big.bin ask exam.log 400 4 24;
echo | $L $N/small.bin+$N/big.bin bring exam.log 400 4; echo exam $(date +%T)
echo | $L $N/small.bin+$N/big.bin chain boards.log; echo | $L $N/small.bin+$N/big.bin says boards.log; echo chain $(date +%T)
echo | $L $N/small.bin+$N/big.bin ask read.log 1000000000 4 24; echo | $L $N/small.bin+$N/big.bin bring read.log 1000000000 4; echo read $(date +%T)
