import json,subprocess
sha=lambda b: subprocess.check_output(['git','rev-parse','origin/research/opus/'+b],text=True).strip()
gap,luck,rest='a36b7fe1d28f86d3e04180364bacc1a4852ca36b',sha('luck'),sha('restart-value')
ex=lambda n,f: f'cargo build --locked --release -p blockfish --features {f} --example {n}'
J=[]
add=lambda n,c,b,r: J.append(dict(name=n,commit=c,build=b,run=r))
for i,p in enumerate(([23,28,29],[30,31,32],[33,34,35],[36,37,38])):
    add(f'audit-{i+1}',gap,ex('exit_regret','exit-study'),f'for s in {" ".join(map(str,p))}; do "$BIN/exit_regret" "$NET" 25 64 10 5 32 $s wide > "$OUT/$s.csv" 2> "$OUT/$s.txt"; done')
for i in range(10):
    add(f'cross-{i}',luck,ex('luck','split-study'),f'sed -n "{8*i+1},{8*i+8}p" research/luck/cross.txt | xargs -P 4 -L 1 bash -c \'"$BIN/luck" cross $0 $1 $2 > "$OUT/$0-$1.csv"\'')
add('restart-games',rest,ex('restart_trails','split-study,convert-study'),'grep " test" research/restart_value/games.txt | tail -4 | xargs -P 4 -L 1 bash -c \'"$BIN/restart_trails" $0 $1 $2 $3 > "$OUT/$3-$1.jsonl"\'')
for i in range(4):
    add(f'restart-systems-{i}',rest,ex('restart_trails','split-study,convert-study'),f'sed -n "{4*i+1},{4*i+4}p" research/restart_value/systems.txt | xargs -P 4 -L 1 bash -c \'"$BIN/restart_trails" $0 $1 $2 $3 > "$OUT/$1.jsonl"\'')
m='cd research/optimality_gap/model && cargo build --locked --release'; B='"$CARGO_TARGET_DIR/release/optimality-gap"'
for s in ('IVTO','VOJL'): add(f'small-{s}',gap,m,f'{B} {s} 3 3 16000 > "$OUT/{s}.csv"')
add('exact-22',luck,m,f'for s in iIVO IVTO VOJL; do {B} $s 2 2 200000 luck flux 3 > "$OUT/$s-22.txt"; done')
for s in ('iIVO','IVTO','VOJL'): add(f'exact-33-{s}',luck,m,f'{B} {s} 3 3 200000 luck flux 3 > "$OUT/{s}-33.txt"')
for i in range(2):
    add(f'judges-flux-{i}',luck,ex('judges','exit-study'),f'seq {301+4*i} {304+4*i} | xargs -P 4 -I{{}} bash -c \'"$BIN/judges" flux 32 50 185 1 {{}} flux:32:0 flux:32:32 "$NET:32:0" "$NET:32:32" > "$OUT/{{}}.csv"\'')
json.dump(J,open('research/batch/jobs.json','w'),indent=1,ensure_ascii=False); print(len(J))
