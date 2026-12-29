"""grade.py FILE..     What betting on luck from the first lock is worth, from `early`. In lucky games a lock costs -log(mean(exp(-T c)))/T over its futures, c with the luck left in (the measure of #285);
on average it costs the mean with the luck off. V2 Wide's lock minus the rule's, in % of the pace; nothing where they agree. Whole walks only, resampled whole. The times are how much likelier the target becomes if LOCKS locks
before the switch line are played so: exp(T * rows saved * LOCKS), and with .78 of its log, which is what whole games gave of it in #281."""
import gzip, sys, numpy as np
PACE = .535; RULES = [(1.35, 60), (1.67, 41)]
def price(x, T): return -np.log(np.mean(np.exp(-T * (x - x.mean())))) / T + x.mean()
B, whole = {}, set()
for f in sys.argv[1:]:
    for l in gzip.open(f, 'rt') if f.endswith('.gz') else open(f):
        if not l.endswith('\n'): continue
        v = l.rstrip('\n').split('\t')
        if v[1] == 'end': whole.add((f, v[0])); continue
        B.setdefault((f, v[0]), []).append((int(v[1]), [None if x == '-' else [np.array(y.split(','), float) / 1000 for y in x.split(';')] for x in v[2:]]))
walks = sorted(whole); print(len(walks), 'whole walks,', sum(len(B[w]) for w in walks), 'locks;', len(B) - len(walks), 'cut off by the clock'); W = np.random.default_rng(1).multinomial(len(walks), np.ones(len(walks)) / len(walks), 10000)
say = lambda v, V: '%+.3f%% [%+.3f, %+.3f]' % (v, *np.percentile(V, [2.5, 97.5]))
for k, (T, LOCKS) in enumerate(RULES):
    for lo, hi in ((1, 60), (1, 12), (13, 36), (37, 60)):
        n, d, m, c = (np.zeros(len(walks)) for _ in range(4))
        for i, w in enumerate(walks):
            for t, x in B[w]:
                if lo <= t <= hi:
                    n[i] += 1
                    if x[k]: a, A, b, Bb = x[k]; c[i] += 1; d[i] += price(A, T) - price(Bb, T); m[i] += a.mean() - b.mean()
        f = lambda y: (100 / PACE * y.sum() / n.sum(), 100 / PACE * (W @ y) / (W @ n)); D, M = f(d), f(m); up = lambda v, z=1: np.exp(z * T * v / 100 * PACE * LOCKS)
        print(f'T {T}, locks {lo:2d}-{hi}: another lock on {c.sum() / n.sum():.1%} ({c.sum():.0f}); saves in lucky games {say(*D)}, on average {say(*M)}' + (f'\n    over {LOCKS} locks x{up(D[0]):.2f} [{up(np.percentile(D[1], 2.5)):.2f}, {up(np.percentile(D[1], 97.5)):.2f}], with .78 of the log x{up(D[0], .78):.2f}; the average game longer by {-M[0] / 100 * LOCKS:.2f} pieces' if (lo, hi) == (1, 60) else ''))
