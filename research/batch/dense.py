"""Jobs that compare the dense networks: the endless race, and V2 Wide on development seeds.
Prints jobs.json."""
import json
J = []
NETS = 'mkdir n; R=../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > n/small.bin; cp "$NET" n/a2.bin; for x in 512-32 1024-64 2048-64 1024-256-64 1024-64-l0.5 1024-64-l0.9 none-512-32 none-1024-64 none-2048-64; do cp $R/nn-$x/net.bin n/$x.bin; done; cd n; '
for x in ('small.bin', *(f'{"none" if x.startswith("none") else "small.bin"}+{x}.bin' for x in
          '512-32 1024-64 2048-64 1024-256-64 1024-64-l0.5 1024-64-l0.9 none-512-32 none-1024-64 none-2048-64'.split())):
    J.append(dict(name='race-' + x.replace('.bin', '').replace('+none', ''), commit='fea23065eeeb831b465f906ed2c060531dd46089',
        build='cargo build --locked --release -p blockfish --features exit-study --example exit_value',
        run=NETS + f'"$BIN/exit_value" measure {x} 16 0 400000 41 | tee "$OUT/race.txt"; "$BIN/exit_value" measure {x} 64 64 100000 42 | tee -a "$OUT/race.txt"'))
FIRST, GAMES = 940001, 1500
def add(name, args, size):
    for k in range(GAMES // size):
        a = FIRST + k * size
        J.append(dict(name=f'dev-{name}-{k}', commit='4438f5ae2d46eb47006e38cbcd5ad2f20203aede',
            build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example deep',
            run=NETS + f'seq {a} {a + size - 1} | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/deep" small.bin+1024-64.bin {args} > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/games.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/games.csv")" -eq {size}'))
add('base', '4 a2.bin 0', 150)
add('small', '4 small.bin 0', 150)
add('mid', '4 small.bin+1024-64.bin 999', 150)
add('big', '4 small.bin+1024-256-64.bin 999', 150)
add('none', '4 none+none-1024-64.bin 999', 150)
add('few', '4 small.bin+1024-256-64.bin 128', 150)
add('none3', '12 none+none-1024-64.bin 999', 125)
add('every', '4 small.bin+1024-64.bin every', 75)
print(json.dumps(J, indent=1))
