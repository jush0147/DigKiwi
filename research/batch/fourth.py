"""Jobs that record a fourth round with the first network from Colab. Usage: fourth.py COMMIT
Parts 0 to 9 are plain play, 10 to 19 try a lock that looks worse on every eighth lock. Part 0 also keeps the nets."""
import json, sys
C, R = sys.argv[1], '../batch/research/batch/results'
assert len(C) == 40
J = []
for k in range(20):
    J.append(dict(name=f'fourth-{k}', commit=C, build='cargo build --locked --release -p blockfish --features exit-study --example exit_value',
        run=f'gunzip -c {R}/nets-self/small.bin.gz > small.bin; cp {R}/gpu-1024-512-512-512-64/net.bin dense.bin; sha256sum small.bin dense.bin > "$OUT/nets.txt"; '
            f'CLEAN=1 STRAY={0.125 if k > 9 else 0} "$BIN/exit_value" log "$DATA/part-{k}.log" small.bin+dense.bin 16 450000 {7000 + k} | tee "$OUT/log.txt"'
            + ('; cp small.bin dense.bin "$DATA"' if k == 0 else '')))
json.dump(J, open('research/batch/jobs.json', 'w'), indent=1)
print(len(J), J[0]['run'], J[19]['run'], sep='\n')
