"""Players that prepare for lucky futures: how often they finish within 161, and their mean. Usage: tilt.py COMMIT > jobs.json"""
import json, sys
C, J = sys.argv[1], []
N = 'R=$PWD/../batch/research/batch/results; mkdir n; cd n; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp "$NET" a2.bin; cp $R/nn-1024-256-64/net.bin big.bin; cp $R/nn-1024-64/net.bin judge.bin; '
F = '-7.793,1.8533,1.235,0.648,0.4789'
for k in range(40):
    s = 71001 + k
    J.append(dict(name=f'tilt-{k}', commit=C, build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study,split-study --example rare',
        run=N + f'printf "0\\n1\\n2\\n4\\n" | xargs -P 4 -I{{}} sh -c \'echo {s} | TILT={{}} "$BIN/rare" small.bin+big.bin a2.bin:4:0 {F} 161 64 > "$OUT/{s}-{{}}.txt"\'; test "$(cat "$OUT"/{s}-*.txt | wc -l)" -eq 4'))
for t in (1, 2, 4):
    for k in range(10):
        a = 940001 + 150 * k
        J.append(dict(name=f'mean-{t}-{k}', commit=C, build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example deep',
            run=N + f'export TILT={t}; seq {a} {a + 149} | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/deep" small.bin+judge.bin 4 a2.bin 0 > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/games.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/games.csv")" -eq 150'))
print(json.dumps(J, indent=1))
