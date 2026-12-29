"""Leaving hopeless games by their expected count (research/headroom/leave of research/opus/headroom). Usage: leave.py COMMIT trace > jobs.json, or leave.py COMMIT split BASE < rule.json > jobs.json, or leave.py COMMIT console BASE < console_rule.json > jobs.json"""
import json, sys
C, kind = sys.argv[1:3]; B = 'cargo build --locked --release -p blockfish --features "exit-study split-study" --example tail'
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/gpu-1024-512-512-512-64/net.bin dense.bin; sha256sum small.bin dense.bin > "$OUT/nets.txt"; '
if kind == 'trace':
    N = 24; run = lambda k: R + f"cat research/headroom/leave/good.txt research/headroom/leave/some.txt | cut -d, -f1 | sort -u | awk 'NR % {N} == {k}' > todo.txt; mkdir -p t; JUDGE=32:32 xargs -P4 -I{{}} sh -c 'echo {{}} | $BIN/tail small.bin+dense.bin trace > t/{{}}.csv' < todo.txt; cat t/*.csv | gzip -9 > \"$OUT/trace.csv.gz\"; wc -l < todo.txt; ls t | wc -l"
    J = [dict(name=f'leave-trace-{k}', commit=C, build=B, run=run(k)) for k in range(N)]
else:
    base = sys.argv[3]; rule = json.load(sys.stdin); cut = rule['leave_above']; fit = 'LEAVE_FIT=' + ','.join(map(str, rule['fit'])) + ' ' if kind == 'console' else ''
    def split(name, k, target, line, players):
        L = ','.join(map(str, cut[str(target)])); return dict(name=f'{name}-{k}', commit=C, build=B, run=R + f"python3 -c \"import hashlib; print(int(hashlib.sha256(f'{base} {name} {k}'.encode()).hexdigest()[:15], 16))\" | {fit}LEAVE={L} JUDGE=32:32 timeout 10000 $BIN/tail small.bin+dense.bin -8.370,1.8660,1.363,0.7540,0.5299 {target} 64:{line}:36 4 {players} > \"$OUT/tail.csv\" || true; cat \"$OUT/tail.csv\"")
    if kind == 'split': J = [split('leave-split', k, 165, 177, 'plain*3 price:48:6:150:0.00001:18:1.35') for k in range(28)] + [split('leave-check', k, 175, 181, 'plain*3') for k in range(8)]
    else: J = [split(f'leave-console-{T}', k, T, 177, f'plain*3 price:48:6:150:0.00001:18:{tilt}') for k in range(14) for T, tilt in ((165, 1.35), (160, 1.67))]
print(json.dumps(J, indent=1))
