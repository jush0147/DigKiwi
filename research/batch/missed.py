"""Good first locks that the player rates badly. Usage: missed.py COMMIT > jobs.json"""
import json, sys
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/nn-1024-256-64/net.bin dense.bin; N=small.bin+dense.bin; '
def job(k):
    run = R + f'''one() {{ echo $1 | "$BIN/limit" small.bin+dense.bin missed 256:48 6 0.8 4:12:12:3 24:240:12 > far$1; echo $1 | "$BIN/limit" small.bin+dense.bin missed 256:48 3 -99 4:12:12:3 24:240:12 > all$1; }}; export -f one; export BIN; seq {8100000 + 4 * k} {8100003 + 4 * k} | timeout 10000 xargs -P 4 -I X bash -c 'one X'; cat far8* > "$OUT/far.csv"; cat all8* > "$OUT/all.csv"; wc -l "$OUT"/*.csv'''
    return dict(name=f'missed-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features exit-study --example limit', run=run)
print(json.dumps([job(k) for k in range(20)], indent=1))
