"""Jobs that vary how V2 Wide searches once its leaf is good. Prints jobs.json."""
import json
J = []
NETS = 'mkdir n; R=../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > n/small.bin; for x in 1024-64 1024-256-64; do cp $R/nn-$x/net.bin n/$x.bin; done; cd n; '
FIRST, GAMES, SIZE = 940001, 1500, 150
def add(name, times):
    for k in range(GAMES // SIZE):
        a = FIRST + k * SIZE
        J.append(dict(name=f'reach-{name}-{k}', commit='1e4d58d7bf2823a732cd16cf35848133b90063b6',
            build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example deep',
            run=NETS + f'seq {a} {a + SIZE - 1} | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/deep" small.bin+1024-64.bin {times} small.bin+1024-256-64.bin 999 > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/games.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/games.csv")" -eq {SIZE}'))
# Shorter looks get more futures for about the same time.
add('7', '8:1:10:7')
add('8', '6:1:10:8')
add('9', '5:1:10:9')
add('12', '3:1:10:12')
add('m600', '4:1:10:10:600')
add('m2000', '4:1:10:10:2000')
print(json.dumps(J, indent=1))
