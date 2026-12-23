"""Whole development games of V2 Wide with the networks from Colab, on the seeds of dense.py. Usage: dev5.py COMMIT"""
import json, sys
C, R, J = sys.argv[1], '../batch/research/batch/results', []
assert len(C) == 40
for name, net, few in ('g512', 'gpu-1024-512-512-512-64', 64), ('g2048', 'gpu-2048-512-512-512-512-512-512-64', 32):
    for k in range(15):
        a = 940001 + 100 * k
        J.append(dict(name=f'dev-{name}-{k}', commit=C, build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example deep',
            run=f'mkdir n; gunzip -c {R}/nets-self/small.bin.gz > n/small.bin; cp {R}/nn-1024-64/net.bin n/judge.bin; cp {R}/{net}/net.bin n/net.bin; cd n; sha256sum *.bin > "$OUT/nets.txt"; '
                f'seq {a} {a + 99} | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/deep" small.bin+judge.bin 4 small.bin+net.bin {few} > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/games.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/games.csv")" -eq 100'))
json.dump(J, open('research/batch/jobs.json', 'w'), indent=1)
print(len(J), J[0]['run'], J[-1]['run'], sep='\n')
