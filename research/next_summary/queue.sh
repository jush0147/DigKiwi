cd WORK/t3; mkdir -p part
if [ ! -f more.done ]; then
  [ -f part/7 ] || split -b $((16*400*2000)) -d -a 1 more.log part/
  for i in 0 1 2 3 4 5 6 7; do [ -s part/$i.4 ] || { echo | ./limit small.bin+big.bin ask part/$i 400 4 24; echo part $i $(date +%T); }; done
  cat part/?.4 > more.log.4; date > more.done; echo answers ready
fi
export OMP_NUM_THREADS=3 KMP_BLOCKTIME=0 OMP_WAIT_POLICY=passive GOMP_SPINCOUNT=0
for n in svd-160 cost-160-0 next-160-0 board-0 answer-160-0 cost-160-1 next-160-1 board-1 answer-160-1; do grep -q "\"$n\"" exam.txt 2>/dev/null || python3 exam.py 3 $n >> exam.txt 2>> errors.txt; done; echo main marks done
for r in "cost 160 0" "next 160 0" "cost 160 1" "next 160 1" "cost 40 0" "next 40 0" "cost 80 0" "next 80 0" "cost 20 0" "next 20 0"; do set -- $r; [ -s $1-$2-$3.pt ] || python3 learn.py $1 $2 5000 $3 3 >> learned.txt 2>> errors.txt; done; echo learned
for n in svd-20 svd-80 svd-160 cost-160-0 next-160-0 board-0 answer-160-0 cost-160-1 next-160-1 board-1 answer-160-1 cost-80-0 next-80-0 answer-80-0 cost-40-0 next-40-0 answer-40-0 cost-20-0 next-20-0 answer-20-0; do grep -q "\"$n\"" exam.txt 2>/dev/null || python3 exam.py 3 $n >> exam.txt 2>> errors.txt; done; date > all.done; echo marked
