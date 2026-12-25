# fit.sh OUT PASSES RATE starts|all LAMBDA LOG..  (FROM=dense unless FROM is set, FROM= for scratch)
out=$1; p=$2; rate=$3; which=$4; lam=$5; shift 5
d=$(mktemp -d -p .); for f in "$@"; do ln -s "$PWD/$f" "$d/$f"; done
P=../nn/bin/python; $P prep.py $lam $which $d/*.log
FROM=${FROM-../missed/dense.bin} RATE=$rate $P /home/user/digkiwi-rejected/research/legal_limit/nn/train.py $out 1024,256,64 $p $d/*.log | tail -4
$P score.py $out | tail -2
rm -r "$d"
