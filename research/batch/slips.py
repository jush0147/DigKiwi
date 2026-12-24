"""What endless players lose by their own next lock (`limit NET slips`), their rates, and their 100L games. Usage: slips.py COMMIT > jobs.json"""
import json, sys
R = 'T0=$(date +%s); R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/nn-1024-256-64/net.bin dense.bin; N=small.bin+dense.bin; '
# arm: player, boards per seed, seeds per job, locks to play on, locks per thread for the rate
ARMS = dict(a=('16:0', 25, 8, 24, 40000), b=('16:0:256:48', 25, 8, 24, 0), c=('64:0', 25, 12, 12, 40000), d=('256:0', 25, 12, 12, 20000), e=('64:32', 25, 12, 12, 20000), f=('256:48', 25, 20, 12, 10000))
def job(k):
    run = R
    for i, (arm, (who, boards, seeds, locks, rate)) in enumerate(ARMS.items()):
        first = 1000000 * (i + 1) + 100 * k
        if rate: w, c = who.split(':')[:2]; run += f'"$BIN/exit_value" measure $N {w} {c} {rate} {7000 + k} | tail -1 > "$OUT/rate-{arm}.txt"; '
        if arm == 'a': run += f'awk "NR % 20 == {k}" research/atlas/seeds-nest.txt > games; "$BIN/exit_race" games $N 4 solo:16:0 solo:64:0 solo:256:0 solo:64:32 solo:256:48 > "$OUT/games.csv"; '
        run += (f'seq {first} {first + seeds - 1} > todo; split -n r/4 todo {arm}.; for x in {arm}.??; do timeout $(( T0 + 9300 - $(date +%s) )) "$BIN/limit" $N slips {who} {boards} 8:16:{locks} 6:0.8 < $x > "$OUT/$x" & done; '
                f'wait; cat "$OUT"/{arm}.?? > "$OUT/{arm}.csv"; rm "$OUT"/{arm}.??; echo {arm} $(( $(date +%s) - T0 )) >> "$OUT/clock.txt"; ')
    return dict(name=f'slips-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features exit-study --example limit --example exit_value --example exit_race', run=run + 'true')
print(json.dumps([job(k) for k in range(20)], indent=1))
