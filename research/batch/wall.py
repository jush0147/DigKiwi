"""Jobs that estimate the least average any legal player could reach. Usage: wall.py COMMIT > jobs.json"""
import json, sys
C, J, B = sys.argv[1], [], 'cargo build --locked --release -p blockfish --features exit-study --example limit'
assert len(C) == 40
NETS = 'R=$PWD/../batch/research/batch/results; mkdir n; cd n; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp "$NET" a2.bin; cp $R/nn-1024-256-64/net.bin big.bin; cp $R/gpu-1024-512-512-512-64/net.bin deep.bin; '
j = lambda a: '16:9:0:0:0:0:0:30' if a == 1 else f'16:9:0:{a}:16:0:0:30'
A, M, D = 'a2.bin', 'small.bin+big.bin', 'small.bin+deep.bin'
# The longest first, so that four threads end together.
arms = [(D, 2, 60), (M, 2, 180), (D, 1, 60), (M, 3, 60), (A, 3, 180), (M, 1, 180), (D, 2, 20), (D, 1, 20), (M, 2, 60), (M, 3, 20), (M, 1, 60),
        (A, 2, 180), (A, 3, 60), (A, 1, 180), (M, 2, 20), (M, 1, 20), (A, 3, 20), (A, 1, 60), (A, 2, 60), (A, 2, 20), (A, 1, 20)]
for k in range(20):
    todo = '\\n'.join(f'{n} {j(a)} {w} {950001 + 2 * k + i}' for n, a, w in arms for i in (0, 1))
    J.append(dict(name=f'wall-{k}', commit=C, build=B, run=NETS + f'printf "{todo}\\n" | xargs -P 4 -L1 sh -c \'x=$(echo $3 | "$BIN/limit" $0 search $2 3 1 1 1 $1); echo "$0,$1,$2,$x" >> "$OUT/$3-$(echo $0 | tr -d +.)-$2-$(echo $1 | tr -d :).one"\'; cat "$OUT"/*.one > "$OUT/wall.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/wall.csv")" -eq {2 * len(arms)}'))
judges = ' '.join(f'{n}={j(a)}' for n in (A, M, D) for a in (1, 2, 3))
for k in range(4):
    J.append(dict(name=f'doubt-{k}', commit=C, build=B, run=NETS + f'seq {9100 + 10 * k} {9109 + 10 * k} | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/limit" a2.bin doubts 300 64 64 {judges} > "$OUT/{{}}.csv"\''))
print(json.dumps(J, indent=1))
