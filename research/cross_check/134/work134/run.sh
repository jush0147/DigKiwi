cd /tmp/claude-0/s/894924487635/scratchpad/verify/work134; X=/tmp/claude-0/s/894924487635/scratchpad/verify/work134/limit_fix; N=/tmp/claude-0/s/894924487635/scratchpad/audit/118/d/small.bin
for i in $(seq 1 40); do echo "$((981000+i)) $((982000+i))"; done >s40
head -20 s40 >s20
MIX=15.21,1.74,21.4,9.84,10.22,26.5,26.5 timeout 200 $X $N crossed 600 25 <s40 >mix.csv
MIX=1,1,1,1,1,1,1 timeout 200 $X $N crossed 600 25 <s20 >unif.csv
ORDER=1 timeout 200 $X $N crossed 600 40 <s20 >bagfix.csv
ORDER=2 timeout 200 $X $N crossed 600 40 <s20 >freefix.csv
date >done
