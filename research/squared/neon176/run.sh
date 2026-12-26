cd confirm; N=../specialist/dry/src; X=target/replan/release/examples/exit_value
for s in 20261232 $(cat seeds.txt); do
  echo ">>> base_256_48 seed=$s"; $X measure $N/small.bin+$N/dense.bin 256 48 5000 $s
  echo ">>> replan_128_32 seed=$s"; REPLAN=3 REPLAN_MARGIN=0.25 REPLAN_W=128 REPLAN_C=32 REPLAN_LOG=1 $X measure $N/small.bin+$N/dense.bin 256 48 5000 $s
done
