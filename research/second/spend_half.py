"""spend_half.py BOARDS SIGHT ROOM..     What half of the luck is worth to the player of #411: its own rule for spending trials (`spend` of research/cheap_trials/spend.py), once on trials with the whole luck
taken off and once with half of it, on the same futures (two sets of 48), graded with the prices of part two (ROOM: output of `second_level`, other futures). The numbers of the rule are fitted
again for each, on four fifths of the walks, graded on the last fifth. Prints the table for `steady.rs` as well."""
import sys, os, re, math, numpy as np
src = open(os.path.join(os.environ['CHEAP'], 'spend.py')).read(); code = '\n'.join(l for l in src.split("if __name__")[0].split('\n')); i, j = code.index('cls = lambda'), code.index('say = lambda')
PACE = float(os.environ['PACE'])
W, D, S = {}, {}, {}
for l in open(sys.argv[1]): p = l.rstrip('\n').split('\t'); W[p[0], p[1]] = [float(x.split(',')[3]) for x in p[2].split(';')]
def read(l): s, t, *x = l.rstrip('\n').split('\t'); return (s, t), x
for l in open(sys.argv[2]):
    k, x = read(l); S[k] = {(y.split('=')[0].rsplit(':', 1)[0].rsplit(':', 1)[1], int(y.split('=')[0].rsplit(':', 1)[1])): np.array(y.split('=')[1].split(','), float) for y in x}
for f in sys.argv[3:]:
    for l in open(f): k, x = read(l); D[k] = {(y.split('=')[0].split(':')[0], int(y.split('=')[0].split(':')[1])): np.array(y.split('=')[1].split(','), float) for y in x[1:]}
keys = [k for k in S if k in D and D[k]]; walks = sorted({k[0] for k in keys}); at = np.array([walks.index(k[0]) for k in keys]); fold = at % 5; R = np.random.default_rng(1).multinomial(len(walks), np.ones(len(walks)) / len(walks), 10000)
ci = lambda x: (lambda g: f'{g.sum() / len(keys):+.3f}% [{np.percentile((R @ g) / (R @ np.bincount(at)), 2.5):+.3f}, {np.percentile((R @ g) / (R @ np.bincount(at)), 97.5):+.3f}]')(np.bincount(at, x, len(walks)))
print(len(keys), 'boards with a choice,', len(walks), 'walks; savings a board with a choice, in % of the locks a row costs'); G = {}
for judge in ('quick', 'trials'):
    for name, c in (('whole', 1.), ('half', .5), ('none', 0.)):
        B, T = {}, {}
        for k in keys:
            js = sorted((j for v, j in D[k] if v == judge), key=lambda j: (j != 0, W[k][j])); js = [j for j in js if ('in', j) in S[k]]
            B[k] = ([float(W[k][j] - W[k][0]) for j in js], [D[k][judge, j] for j in js]); T[k] = np.array([S[k]['in', j] + c * (S[k]['off', j] - S[k]['in', j]) for j in js])
        space = dict(np=np, math=math, B=B, T=T, keys=keys); exec(code[i:j], space); full = space['fit'](range(len(keys)))
        if judge == 'quick': print(f'  luck taken off: {name}'); [print('    [' + ', '.join(f'{v:.4f}' for v in x) + '],') for x in full]
        P = [space['fit'](np.flatnonzero(fold != f)) for f in range(5)]; gain, plays, other = np.zeros(len(keys)), np.zeros(len(keys)), 0
        for n, k in enumerate(keys):
            s, x = B[k]
            if len(s) < 2: continue
            for part in (slice(0, 48), slice(48, 96)): j2, z = space['spend'](s, T[k][:, part], P[fold[n]], 48, 80, 1e-6); gain[n] += (x[0] - x[j2]).mean() / 2; plays[n] += z / 2; other += j2 > 0
        G[judge, name] = gain * 100 / PACE; print(f'{judge:6} prices, {name:5} luck off: saves {ci(G[judge, name])}, trials {plays.mean():.1f} a board, other lock {other / 2 / len(keys):.1%}')
    print(f'{judge:6} prices: half less whole {ci(G[judge, "half"] - G[judge, "whole"])}')
