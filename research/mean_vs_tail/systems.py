"""Pool registered systems and compare with unconditional games. Usage: python3 systems.py g4.csv.gz g3.csv.gz"""
import csv, glob, gzip, json, math, statistics as st, sys
want = [l.split() for l in open('systems.txt')]
runs = {}
for seed, n, tilt, arm in want:
    d = json.load(open(f'results/systems/{arm}-{seed}.json'))
    assert (d['seed'], str(d['n']), str(d['tilt']), d['strategy']) == (seed, n, tilt, arm)
    runs.setdefault(arm, []).append(d)
games = {}
for f in sys.argv[1:]:
    for r in csv.DictReader(gzip.open(f, 'rt')):
        games.setdefault(r['strategy'], []).append(int(r['pieces']) if r['status'] == 'finish' else 999)
for arm, ds in runs.items():
    print(f'\n{arm}: {len(ds)} systems, min ESS {min(d["min_ess"] for d in ds):.1f}, root families at <=161 {[d["roots161"] for d in ds]}')
    g = games.get(arm)
    if g: x = [a for a in g if a < 999]; print(f'  games {len(g)} mean {st.mean(x):.2f} sd {st.stdev(x):.2f}')
    for t in (159, 161, 163, 165, 167, 170, 173, 175):
        p = [d['p'][str(t)] for d in ds]; m = st.mean(p); se = st.stdev(p) / math.sqrt(len(p))
        s = f'  <={t} {m:.2e} se {se:.1e} median {st.median(p):.1e} top share {max(p)/sum(p) if m else 0:.2f} zero {sum(q == 0 for q in p)}'
        if g:
            k = sum(a <= t for a in g); q = k / len(g); z = (m - q) / math.sqrt(se**2 + max(q, 1/len(g)) * (1 - q) / len(g))
            s += f' | games {k}/{len(g)} = {q:.2e} z {z:+.2f}'
        print(s)
