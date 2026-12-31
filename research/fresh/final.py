"""final.py DIR     The whole games: DIR/v2/SEED.jsonl of digkiwi-play and DIR/NAME.tsv of fresh_play on the seeds in DIR/seeds.txt. Pieces, paired with V2 Wide 48 Net, 95% by games."""
import sys, json, glob, os, numpy as np
D = sys.argv[1]; seeds = open(D + '/seeds.txt').read().split(); P = {'v2': {}}
for s in seeds:
    e = json.loads(open(f'{D}/v2/{s}.jsonl').read().splitlines()[-1]); P['v2'][s] = (e['cleared'], e['pieces'])
for f in sorted(glob.glob(D + '/*.tsv')):
    P[os.path.basename(f)[:-4]] = {v[0]: (int(v[2]), int(v[3])) for v in (l.split('\t') for l in open(f)) if v[1] == 'end'}
r = np.random.default_rng(1); W = r.integers(0, len(seeds), (10000, len(seeds)))
open(D + '/games.csv', 'w').write('seed,' + ','.join(P) + '\n' + ''.join(s + ',' + ','.join(str(P[p][s][1]) if P[p][s][0] == 100 else 'lost' for p in P) + '\n' for s in seeds))
for p, g in P.items():
    ok = [s for s in seeds if g[s][0] == 100]; x = np.array([g[s][1] for s in seeds], float); d = x - np.array([P['v2'][s][1] for s in seeds]); b = np.percentile(d[W].mean(1), [2.5, 97.5])
    print(f'{p:9} games {len(g)} finished {len(ok)} mean {x.mean():.2f} sd {x.std(ddof=1):.2f} best {x.min():.0f}  minus v2 {d.mean():+.2f} [{b[0]:+.2f}, {b[1]:+.2f}]  better/same/worse {(d<0).sum()}/{(d==0).sum()}/{(d>0).sum()}')
