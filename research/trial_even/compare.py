"""compare.py BOARDS ROOM.. -- NAME=FILE:SHARE:CAP..    The exam of research/second/spend_half.py for several ways to try locks out: FILE holds the trials (`second_sight`, `trial_even`), SHARE the part
of the luck that is taken off, CAP the most trials a decision. The first way is what the others are compared with. CHEAP: folder of spend.py. 95% by whole walks."""
import sys, os, math, numpy as np
k = sys.argv.index('--'); ways = [(n, *v.rsplit(':', 2)) for n, v in (x.split('=') for x in sys.argv[k + 1:])]; PACE = .535
code = open(os.path.join(os.environ['CHEAP'], 'spend.py')).read(); code = code[code.index('cls = lambda'):code.index('say = lambda')]; W, D, S = {}, {}, {}
for l in open(sys.argv[1]): p = l.rstrip('\n').split('\t'); W[p[0], p[1]] = [float(x.split(',')[3]) for x in p[2].split(';')]
def read(l): s, t, *x = l.rstrip('\n').split('\t'); return (s, t), x
for f in {w[1] for w in ways}: S[f] = {k: {(a.split(':')[2], int(a.split(':')[3])): np.array(v.split(','), float) for a, v in (y.split('=') for y in x)} for k, x in map(read, open(f))}
for f in sys.argv[2:k]:
    for l in open(f): b, x = read(l); D[b] = {(a.split(':')[0], int(a.split(':')[1])): np.array(v.split(','), float) for a, v in (y.split('=') for y in x[1:])}
keys = [b for b in W if D.get(b) and all(b in s for s in S.values())]; walks = sorted({b[0] for b in keys}); at = np.array([walks.index(b[0]) for b in keys]); fold = at % 5; R = np.random.default_rng(1).multinomial(len(walks), np.ones(len(walks)) / len(walks), 10000); N = R @ np.bincount(at)
def ci(x): g = np.bincount(at, x, len(walks)); q = np.percentile((R @ g) / N, [2.5, 97.5]); return f'{g.sum() / len(keys):+.3f}% [{q[0]:+.3f}, {q[1]:+.3f}]'
print(len(keys), 'boards with a choice,', len(walks), 'walks')
for judge in ('trials', 'quick'):
    base = None; print('prices by the', {'trials': 'strong follower (#411)', 'quick': 'quick follower'}[judge])
    for name, f, share, cap in ways:
        B, T, c = {}, {}, float(share)
        for b in keys:
            js = sorted((j for v, j in D[b] if v == judge), key=lambda j: (j != 0, W[b][j])); js = [j for j in js if ('in', j) in S[f][b]]
            B[b] = ([float(W[b][j] - W[b][0]) for j in js], [D[b][judge, j] for j in js]); T[b] = np.array([S[f][b]['in', j] + c * (S[f][b]['off', j] - S[f][b]['in', j]) for j in js])
        space = dict(np=np, math=math, B=B, T=T, keys=keys); exec(code, space); P = [space['fit'](np.flatnonzero(fold != i)) for i in range(5)]; gain, plays, other = np.zeros(len(keys)), np.zeros(len(keys)), 0
        for n, b in enumerate(keys):
            s, x = B[b]
            if len(s) < 2: continue
            for part in (slice(0, 48), slice(48, 96)): j, z = space['spend'](s, T[b][:, part], P[fold[n]], 48, int(cap), 1e-6); gain[n] += (x[0] - x[j]).mean() / 2 * 100 / PACE; plays[n] += z / 2; other += j > 0
        base = gain if base is None else base; print(f'  {name:22} saves {ci(gain)}, trials {plays.mean():.1f}, other lock {other / 2 / len(keys):.1%}' + ('' if gain is base else f'; less {ways[0][0]}: {ci(gain - base)}'))
