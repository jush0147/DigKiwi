"""Recordings by a weak and a stronger teacher with the same network. Usage: teacher.py COMMIT > jobs.json"""
import json, sys
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/nn-1024-256-64/net.bin dense.bin; '
def job(w, k):
    return dict(name=f'teacher{w}-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features exit-study --example exit_value',
                run=R + f'CLEAN=1 "$BIN/exit_value" log "$DATA/part-{k:02}.log" small.bin+dense.bin {w} 375000 {(7000 if w == 16 else 7100) + k} | tee "$OUT/log.txt"')
print(json.dumps([job(w, k) for w in (64, 16) for k in range(20)], indent=1))
