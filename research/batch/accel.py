"""Neon's faster V2 Wide 48 Net (#128) on the 3,000 seeds of #113, and its speed next to main. Usage: accel.py > jobs.json"""
import json
FAST, MAIN = 'dc76dfb695ecf256cd32caa2ead35cdf445e89e5', '46e2445bdbeb033fbf6ed27e22734c0b192c2ab1'
B = 'cargo build --locked --release -p blockfish --features convert-study,block-stacker --bin digkiwi-play'
build = f'{B}; cp "$CARGO_TARGET_DIR/release/digkiwi-play" ../faster; git fetch -q --depth 1 origin {MAIN}; git worktree add -q --detach ../main {MAIN}; (cd ../main; {B}); cp "$CARGO_TARGET_DIR/release/digkiwi-play" ../base; ! cmp -s ../faster ../base'
O = '--strategy wide_v2 --samples 4 --leaf'
CUT = "import json,sys; [print(sys.argv[1],sys.argv[2],i,json.loads(l)['wall_us'],sep=',') for i,l in enumerate(sys.stdin) if 'wall_us' in l]"
def job(k):
    run = (f'awk "NR % 20 == {k}" ../batch/research/batch/seeds-113.txt > seeds; n=0; for s in $(sed -n 1,6p seeds); do n=$((n+1)); if [ $((n % 2)) = 0 ]; then o="faster main"; else o="main faster"; fi; '
           f'for a in $o; do b=../$a; [ $a = main ] && b=../base; $b {O} --threads 4 --trace --seed $s | python3 -c "{CUT}" $a $s >> "$OUT/time.csv"; done; done; '
           f'one() {{ ../faster {O} --threads 1 --seed $1 | tail -n 1 | python3 -c "import json,sys; x=json.load(sys.stdin); print(x[\'seed\'],x[\'status\'],x[\'cleared\'],x[\'pieces\'],sep=\',\')"; }}; export -f one; '
           'xargs -P 4 -I{} bash -c "one {}" < seeds > "$OUT/games.csv"; test $(wc -l < "$OUT/games.csv") = 150')
    return dict(name=f'accel-{k}', commit=FAST, build=build, run=run)
print(json.dumps([job(k) for k in range(20)], indent=1))
