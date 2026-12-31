#!/bin/sh
# train.sh EXIT_VALUE OUT TAX RULE..     Learns from nothing in a game where every lock onto a board outside the rule costs TAX rows (8 M locks), then goes on with
# a third of the tax (1 M) and with none (3 M). `free..` learns 12 M without tax.
# Before each stage the pace of the player as it is gets measured. A pace set too high lifts the price of every board it visits, and boards never seen look
# cheap: the player then chases those and stops digging. The same happens when a hard rule goes away at once. A player that digs less than 0.2 a lock is given up.
X=$1; O=$2; T=$3; shift 3; export SCRATCH=1
# go RULE TOLL OUT RATE ROUNDS SEED [IN]
go() {
  export ZONE=$1 TOLL=$2
  p=$($X measure ${7:-flux} 6 0 5000 $6 | sed -n 's/.*lock \([0-9.]*\) .* tax \([0-9.]*\) .*/\1 \2/p' | awk '{print $1-$2}')
  PACE=$p $X train $3.bin 6 0 $4 0.7 200000 $5 $6 $7 > $3.log
  q=$(tail -1 $3.log | sed 's/.*lock \([0-9.]*\) .*/\1/'); echo "$3 from $p to $q"
  awk "BEGIN{exit !($q > 0.2)}"
}
for r; do s=$((9000 + $(printf %s "$r" | cksum | cut -d' ' -f1) % 1000)); f=$O/$r; third=$(awk "BEGIN{print $T/3}")
  case $r in
    free*) go free 0 $f-a 0.3 10 $s && go free 0 $f 0.1 5 $((s+1000)) $f-a.bin ;;
    *) go $r $T $f-a 0.3 7 $s && go $r $T $f 0.1 3 $((s+1000)) $f-a.bin && go $r $third $f-o1 0.3 1 $((s+2000)) $f.bin &&
       go free 0 $f-o2 0.3 2 $((s+3000)) $f-o1.bin && go free 0 $f-out 0.1 2 $((s+4000)) $f-o2.bin ;;
  esac
done
