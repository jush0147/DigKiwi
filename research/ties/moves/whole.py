"""whole.py jobs COMMIT     The cloud jobs. The seeds follow from the name below and were fixed before any result.
whole.py read FILE..       Beams four times as wide against the usual ones over the last twelve rows of whole games. 95% by whole seeds."""
import sys, json, hashlib, random
NAME, JOBS, SEEDS, FUTURES = 'end-width', 12, 150, 4
seed = lambda i: int.from_bytes(hashlib.sha256(f'opus {NAME} 2026-12-31 {i}'.encode()).digest()[:8], 'big') >> 4
if sys.argv[1] == 'jobs':
    out = []
    for j in range(JOBS):
        s = ' '.join(str(seed(j * SEEDS + i)) for i in range(SEEDS))
        out.append(dict(name=f'{NAME}-{j}', commit=sys.argv[2], build='cargo build --locked --release -p blockfish --features convert-study,split-study --example end_width', run=f"printf '%s\\n' {s} | timeout 10200 $BIN/end_width 12 {FUTURES} 4 1 4 1:19 4:19 > \"$OUT/end.csv\""))
    print(json.dumps(out, indent=1))
else:
    G, bad = {}, 0
    for f in sys.argv[2:]:
        for l in open(f):
            x = l.strip().split(',')
            if len(x) != 16: bad += 1; continue
            G.setdefault(x[0], []).append([float(v) for v in x[4:]])
    n = sum(map(len, G.values())); print(len(G), 'seeds,', n, 'endings,', bad, 'other lines; topped out', *(sum(r[c] == 999 for g in G.values() for r in g) for c in (0, 3, 6, 9)))
    g = [(sum(r[3] - r[0] for r in v), len(v), sum(r[6] <= 19 for r in v), sum(r[9] <= 19 for r in v), sum(r[3] <= 19 for r in v), sum(r[0] <= 19 for r in v)) for v in G.values()]
    def ci(f):
        q = random.Random(1); t = sorted(f([sum(c) for c in zip(*q.choices(g, k=len(g)))]) for _ in range(4000)); return f'{f([sum(c) for c in zip(*g)]):.4f} [{t[100]:.4f}, {t[3899]:.4f}]'
    print('usual width: mean', sum(r[0] for v in G.values() for r in v) / n, 'locks to the end')
    print('four times as wide, change in locks:', ci(lambda s: s[0] / s[1]), 'shorter', sum(r[3] < r[0] for v in G.values() for r in v), 'longer', sum(r[3] > r[0] for v in G.values() for r in v))
    print('aiming at 19 locks: within 19', sum(x[2] for x in g) / n, '->', sum(x[3] for x in g) / n, 'ratio', ci(lambda s: s[3] / s[2]))
    print('not aiming: within 19', sum(x[5] for x in g) / n, '->', sum(x[4] for x in g) / n, 'ratio', ci(lambda s: s[4] / s[5]))
    for c, w in enumerate(('usual', 'four times', 'usual, aiming', 'four times, aiming')): print(w, 'seconds a lock on one thread', round(sum(r[c * 3 + 1] for v in G.values() for r in v) / n, 3), 'longest', max(r[c * 3 + 2] for v in G.values() for r in v))
