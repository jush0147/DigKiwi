"""Reads the runs of PLAN.md. Usage: read.py research/beam_loss/results"""
import collections, glob, gzip, sys, numpy as np
rng = np.random.default_rng(0); S, W = [], []; order = [l.strip() for l in open('research/beam_loss/seeds.txt')]
for i, s in enumerate(order):
    for l in gzip.open(f'{sys.argv[1]}/{s}.csv.gz', 'rt') if f'{sys.argv[1]}/{s}.csv.gz' in glob.glob(sys.argv[1] + '/*') else []:
        x = l.strip().split(',')
        if x[0] == 'S':
            cap = int(x[5], 16); rows = [cap >> 10 * y & 1023 for y in range(6)]; seen = cov = 0
            for r in rows[::-1]: cov += bin(seen & ~r).count('1'); seen |= r
            S.append(dict(seed=i, shared=int(x[3]), place=int(x[4]), cells=bin(cap).count('1'), top=sum(r > 0 for r in rows), covered=cov, garbage=len(x[8].split()), won=None if x[9] == '-' else [float(v) for v in x[9:13]]))
        if x[0] == 'W': W.append((len(S) - 1, int(x[4]), int(x[5]), int(x[6]), [int(v) for v in x[7].split()]))
b = np.array([w[0] for w in W]); gain = np.array([w[1] for w in W]); fall = np.array([w[2] for w in W]); hand = np.array([w[3] for w in W]); lost = gain > 0
assert not (lost & (fall == 0)).any(), 'a better plan without a fall'
bad, every = np.bincount(b, lost, len(S)), np.bincount(b, minlength=len(S)); per = bad / np.maximum(every, 1); seed = np.array([s['seed'] for s in S])
groups = [np.where(seed == s)[0] for s in np.unique(seed)]
def ci(f): return '%.4f [%.4f, %.4f]' % (f(np.arange(len(S))), *np.percentile([f(np.concatenate([g[rng.integers(len(g), size=len(g))] for g in groups])) for _ in range(10000)], [2.5, 97.5]))
print(f'{len(S)} boards, {len(W)} worlds; share of worlds that lost a better plan', ci(lambda i: bad[i].sum() / every[i].sum()), f'; worse when wider {(gain < 0).mean():.2%}')
print(f'boards with a single lock left, so no worlds, {(every == 0).mean():.1%}; boards with any loss {(per > 0).mean():.1%}, median {np.median(per[every > 0]):.1%}; rows lost where lost: mean {gain[lost].mean() / 1000:.3f}, median {np.median(gain[lost]) / 1000:.3f}; per world {np.maximum(gain, 0).mean() / 1000:.4f}')
won = np.array([(s['won'][0] + s['won'][2]) / 512 if s['won'] else 0. for s in S]); other = np.array([s['won'] is not None for s in S]); k = 184 / .54
print(f'boards with another lock {other.mean():.1%}; rows won there {won[other].mean():+.4f}; the wider lock stands at place {collections.Counter(s["place"] for s in S if s["won"]).most_common(6)} of the stock order')
print('pieces a game won by 8 times the width', ci(lambda i: k * won[i].mean()))
sh = np.array([S[i]['shared'] for i in b]); L = lost.sum()
stage = np.where(hand == 1, 'handed over', np.where(fall <= sh, 'shared locks', 'sampled locks'))
for s in ('shared locks', 'handed over', 'sampled locks'): m = lost & (stage == s); print(f'  {s}: {m.sum() / L:.1%} of the losses, {gain[m].sum() / gain[lost].sum():.1%} of the rows')
for d in range(1, 11): m = lost & (fall == d); r = [W[i][4][d - 1] for i in np.where(m)[0]]; print(f'  lock {d}: {m.sum() / L:.1%}' + (f', best rank there: median {np.median(r):.0f}, 90% {np.percentile(r, 90):.0f}' if r else ''))
for name in ('cells', 'top', 'covered', 'garbage', 'shared'):
    v = np.array([s[name] for s in S]); out = [np.corrcoef(v[m], per[m])[0, 1] for m in (seed < 4, seed >= 4) if m.sum() > 9]
    q = np.quantile(v, [0, 1 / 3, 2 / 3, 1]); t = [per[(v >= a) & (v <= c if i == 2 else v < c)].mean() if ((v >= a) & (v <= c if i == 2 else v < c)).any() else np.nan for i, (a, c) in enumerate(zip(q, q[1:]))]
    print(f'  {name}: correlation with the lost share, first and last four seeds', ' '.join(f'{c:+.2f}' for c in out), '; by thirds', ' '.join(f'{x:.1%}' for x in t))
