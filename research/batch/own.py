"""The control of the shadow's second round: cel4, which sees every cell, learns from its own games in the same way.
Usage: own.py COMMIT > jobs.json; own.py COMMIT RUN > jobs.json for the training after the games"""
import json, sys
C, B = sys.argv[1], 'cargo build --locked --release -p blockfish --features exit-study --example exit_value'
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/see-whole-cel4/net.bin cel4.bin; '
if len(sys.argv) > 2:
    J = [dict(name='own-fit-cel4', commit=C, data=sys.argv[2], pattern='data-own-cel4-*', build=B,
              run=R + 'SEE=cel4 TABLES=$PWD/small.bin bash research/legal_limit/nn/own.sh $PWD/cel4.bin 100 0.7')]
else:
    J = [dict(name=f'own-cel4-{k}', commit=C, build=B,
              run=R + f'CLEAN=1 "$BIN/exit_value" log "$DATA/part-{k}.log" small.bin+cel4.bin 16 1200000 {7000 + k} | tee "$OUT/log.txt"') for k in range(10)]
print(json.dumps(J, indent=1))
