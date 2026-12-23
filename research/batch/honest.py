"""Jobs that compare honest averaging with V2 Wide: an endless race, and whole development games."""
import json
C = 'd8308d9c3e689c107c601b9d1c827c988c4178a9'
BUILD = 'cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example honest --example game'
NETS = 'mkdir n; R=../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > n/small.bin; cp $R/nn-1024-256-64/net.bin n/big.bin; cp $R/nn-1024-64/net.bin n/mid.bin; cd n; '
B = 'small.bin+big.bin'
J = []
def race(name, player, seeds, locks):
    J.append(dict(name='endless-' + name, commit=C, build=BUILD, run=NETS +
        f'seq 5001 {5000 + seeds} | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/honest" {B} {locks} {player} > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/race.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/race.csv")" -eq {seeds}'))
for name, player, locks in (
        ('wide48', f'wide={B}:4:999', 1400), ('wide144', f'wide={B}:12:999', 480),
        ('64-2-64', f'honest={B}:64:2:64', 2000), ('256-2-256', f'honest={B}:256:2:256', 1800),
        ('64-3-32', f'honest={B}:64:3:32', 2000), ('256-3-64', f'honest={B}:256:3:64', 1500),
        ('256-3-128', f'honest={B}:256:3:128', 900), ('256-3-256', f'honest={B}:256:3:256', 500),
        ('64-4-16', f'honest={B}:64:4:16', 600), ('256-4-32', f'honest={B}:256:4:32', 300)):
    race(name, player, 40, locks)
for k in range(10):
    a = 940001 + 150 * k
    J.append(dict(name=f'game-256-3-128-{k}', commit=C, build=BUILD, run=NETS +
        f'seq {a} {a + 149} | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/game" small.bin+mid.bin {B}:4:999 15 {B}:256:3:128 > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/games.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/games.csv")" -eq 150'))
json.dump(J, open('research/batch/jobs.json', 'w'), indent=1)
print(len(J), [j['name'] for j in J])
