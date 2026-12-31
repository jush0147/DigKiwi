#!/bin/sh
# train.sh EXIT_VALUE OUT RULE..     Learns every rule from nothing (8 M locks), then goes on without it (4 M). `free..` learns 12 M.
# PACE is what the player digs when it starts: a pace set too high lifts the price of every board it visits, and boards never seen look cheap.
X=$1; O=$2; shift 2; export SCRATCH=1
last() { sed -n 's/.* pace \([0-9.]*\) .*/\1/p' "$1" | tail -1; }
go() { PACE=$1 ZONE=$2 $X train $3.bin 6 0 $4 0.7 200000 $5 $6 $7 > $3.log; }
for r; do s=$((9000 + $(printf %s "$r" | cksum | cut -d' ' -f1) % 1000)); f=$O/$r
  case $r in
    free*) go 0.33 free $f-a 0.3 10 $s; go $(last $f-a.log) free $f 0.1 5 $((s+1000)) $f-a.bin ;;
    *) go 0.33 $r $f-a 0.3 7 $s; go $(last $f-a.log) $r $f 0.1 3 $((s+1000)) $f-a.bin
       go $(last $f.log) free $f-out-a 0.3 3 $((s+2000)) $f.bin; go $(last $f-out-a.log) free $f-out 0.1 2 $((s+3000)) $f-out-a.bin ;;
  esac
done
