"""Jobs of the formal test: three players on the frozen seeds. Prints jobs.json.
Usage: final.py COMMIT NET REFINE FILE..   COMMIT holds research/dense_leaf/seeds.txt. NET is what the
dense player adds to its leaf, made of n/small.bin and of FILE.., given as NAME=PATH under results/."""
import json, sys
commit, net, refine, files = sys.argv[1], sys.argv[2], sys.argv[3], [x.split('=') for x in sys.argv[4:]]
assert len(commit) == 40
R = '../batch/research/batch/results'
nets = f'S=$PWD/research/dense_leaf/seeds.txt; R=$PWD/{R}; mkdir n; gunzip -c $R/nets-self/small.bin.gz > n/small.bin; cp $R/nn-1024-64/net.bin n/judge.bin; cp "$NET" n/a2.bin; '
nets += ''.join(f'cp $R/{path} n/{name}; ' for name, path in files) + 'cd n; sha256sum *.bin > "$OUT/nets.txt"; '
SIZE, J = 150, []
for name, args in ('plain', '4 none 0'), ('narrow', '4 a2.bin 0'), ('dense', f'4 {net} {refine}'):
    for k in range(3000 // SIZE):
        J.append(dict(name=f'{name}-{k}', commit=commit,
            build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example deep',
            run=nets + f'sed -n {k * SIZE + 1},{(k + 1) * SIZE}p "$S" | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/deep" small.bin+judge.bin {args} > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/games.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/games.csv")" -eq {SIZE}'))
print(json.dumps(J, indent=1))
