"""Boards of a player that sees 20 pieces, played on by one that sees six (`limit NET regions`). Usage: regions.py COMMIT > jobs.json"""
import json, sys
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/nn-1024-256-64/net.bin dense.bin; '
def job(k):
    run = (R + f'seq {971000 + 50 * k} {971000 + 50 * k + 49} > todo; split -n r/4 todo todo.; '
           'for f in todo.??; do "$BIN/limit" small.bin+dense.bin regions 256:0:0:2:64 20 13 20 < $f > "$OUT/$f.csv" & done; wait; '
           'cat "$OUT"/todo.*.csv | sort > "$OUT/boards.csv"; rm "$OUT"/todo.*; test $(cut -d, -f1 "$OUT/boards.csv" | sort -u | wc -l) = 50')
    return dict(name=f'regions-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features exit-study --example limit', run=run)
print(json.dumps([job(k) for k in range(8)], indent=1))
