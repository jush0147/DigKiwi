"""Games that see a chosen distance ahead (`limit NET glimpse`). Usage: glimpse.py COMMIT SEEDS PARTS NAME=NET:AHEAD:DEEP:JUDGE.. > jobs.json"""
import json, sys
commit, seeds, parts = sys.argv[1], sys.argv[2], int(sys.argv[3])
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/see-whole-cel4/net.bin cel4.bin; cp $R/nn-1024-256-64/net.bin dense.bin; '
def job(x, part):
    name, v = x.split('='); net, ahead, deep, judge = v.split(':', 3)
    run = (R + f"awk 'NR % {parts} == {part}' {seeds} > todo; split -n r/4 todo todo.; "
           f'for f in todo.??; do "$BIN/limit" small.bin+{net}.bin glimpse {ahead} {deep} {judge} < $f > "$OUT/$f.csv" & done; wait; '
           'cat "$OUT"/todo.*.csv | sort > "$OUT/games.csv"; rm "$OUT"/todo.*; test $(wc -l < "$OUT/games.csv") = $(wc -l < todo)')
    return dict(name=f'glimpse-{name}' + (f'-{part}' if parts > 1 else ''), commit=commit, build='cargo build --locked --release -p blockfish --features exit-study --example limit', run=run)
print(json.dumps([job(x, p) for x in sys.argv[4:] for p in range(parts)], indent=1))
