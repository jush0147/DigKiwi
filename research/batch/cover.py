"""Networks that also know which columns cover a cell, and games of the sha4 player for one more round.
Usage: cover.py COMMIT > jobs.json; cover.py COMMIT RUN > jobs.json for the training after the games"""
import json, sys
C, B = sys.argv[1], 'cargo build --locked --release -p blockfish --features exit-study --example exit_value'
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/see-whole-sha4/net.bin sha4.bin; '
if len(sys.argv) > 2:
    J = [dict(name='own-fit-sha4', commit=C, data=sys.argv[2], pattern='data-own-sha4-*', build=B,
              run=R + 'SEE=sha4 TABLES=$PWD/small.bin bash research/legal_limit/nn/own.sh $PWD/sha4.bin 100 0.7')]
else:
    J = [dict(name=f'see-whole-{k}', commit=C, data='51248020200', pattern='data-third-*', build=B,
              run=f'WHOLE=1 SEE={k} TABLES=none bash research/legal_limit/nn/run3.sh 1024,256,64 150 0.7') for k in ('cov4', 'cov2')]
    J += [dict(name=f'own-sha4-{k}', commit=C, build=B,
               run=R + f'CLEAN=1 "$BIN/exit_value" log "$DATA/part-{k}.log" small.bin+sha4.bin 16 1200000 {7000 + k} | tee "$OUT/log.txt"') for k in range(10)]
print(json.dumps(J, indent=1))
