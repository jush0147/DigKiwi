"""Neon's early stop (#145, adapt_48) on the 3,000 seeds of #113, and its speed next to main. Usage: adaptive.py > jobs.json"""
import json
NEW, MAIN = '206e02aa95e3668557c8990978d215011dd0ae05', '6e063dc6666e70b3d832d9a09db8944c9f7381cf'
B = 'cargo build --locked --release -p blockfish --features convert-study,block-stacker --bin digkiwi-play'
build = f'{B}; cp "$CARGO_TARGET_DIR/release/digkiwi-play" ../adapt; git fetch -q --depth 1 origin {MAIN}; git worktree add -q --detach ../main {MAIN}; (cd ../main; {B}); cp "$CARGO_TARGET_DIR/release/digkiwi-play" ../base; ! cmp -s ../adapt ../base'
O = '--strategy wide_v2 --samples 4 --leaf'; A = '--adaptive 48 --z 2500 --tol 15'
CUT = "import json,sys; [print(sys.argv[1],sys.argv[2],i,json.loads(l)['wall_us'],json.loads(l).get('worlds',''),sep=',') for i,l in enumerate(sys.stdin) if 'wall_us' in l]"
def job(k):
    run = (f'awk "NR % 20 == {k}" ../batch/research/batch/seeds-113.txt > seeds; n=0; for s in $(sed -n 1,6p seeds); do n=$((n+1)); if [ $((n % 2)) = 0 ]; then o="adapt main"; else o="main adapt"; fi; '
           f'for a in $o; do if [ $a = main ]; then b=../base; x=; else b=../adapt; x="{A}"; fi; $b {O} $x --threads 4 --trace --seed $s | python3 -c "{CUT}" $a $s >> "$OUT/time.csv"; done; done; '
           f'one() {{ ../adapt {O} {A} --threads 1 --seed $1 | tail -n 1 | python3 -c "import json,sys; x=json.load(sys.stdin); print(x[\'seed\'],x[\'status\'],x[\'cleared\'],x[\'pieces\'],sep=\',\')"; }}; export -f one; '
           # Without the new option the new build has to play exactly as main does.
           f'for s in $(sed -n 1,8p seeds); do echo "$s,$(../adapt {O} --threads 4 --seed $s | tail -n 1 | python3 -c "import json,sys; print(json.load(sys.stdin)[\'pieces\'])")" >> "$OUT/off.csv"; done; '
           'xargs -P 4 -I{} bash -c "one {}" < seeds > "$OUT/games.csv"; test $(wc -l < "$OUT/games.csv") = 150')
    return dict(name=f'adaptive-{k}', commit=NEW, build=build, run=run)
print(json.dumps([job(k) for k in range(20)], indent=1))
