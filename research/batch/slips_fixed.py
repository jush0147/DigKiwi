"""Arm f of slips.py again on new boards, with a fixed number of boards, so that no hard board is cut off. Usage: slips_fixed.py COMMIT > jobs.json"""
import json, sys
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/nn-1024-256-64/net.bin dense.bin; N=small.bin+dense.bin; T0=$(date +%s); '
def job(k):
    s = 7000000 + 100 * k
    run = R + (f'seq {s} {s + 47} > todo; split -n r/4 todo f.; for x in f.??; do timeout 9800 "$BIN/limit" $N slips 256:48 5 8:16:12 6:0.8 < $x > "$OUT/$x" & done; wait; '
               'wc -l "$OUT"/f.??; cat "$OUT"/f.?? > "$OUT/f.csv"; rm "$OUT"/f.??; echo f $(( $(date +%s) - T0 )) > "$OUT/clock.txt"')
    return dict(name=f'slipsfixed-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features exit-study --example limit', run=run)
print(json.dumps([job(k) for k in range(20)], indent=1))
