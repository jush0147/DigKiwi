"""slow_after.py FILE..   After the fact: the main number of `slow_grade.py` with other multiples of the luck, by halves of the walks, and later in the slow walks, where the boards are its own."""
import sys, numpy as np
A = {}
for f in sys.argv[1:]:
    for l in open(f):
        p, s, *x = l.rstrip('\n').split('\t')
        if len(x) == 6: A.setdefault((p == 'plain', s, f), []).append([float(v) for v in x])
P = [np.array(v) for k, v in A.items() if k[0]]; S = [np.array(v) for k, v in A.items() if not k[0]]; r = np.random.default_rng(1)
def gap(P, S, c):
    f = lambda W: (np.array([(z[:, 0] - c * z[:, 1]).sum() for z in W]), np.array([10. * len(z) for z in W])); (a, n), (b, m) = f(P), f(S); g = lambda y, k, R: (R @ y) / (R @ k); R, Q = (r.multinomial(len(W), np.ones(len(W)) / len(W), 20000) for W in (P, S))
    return 100 * (b.sum() / m.sum() / (a.sum() / n.sum()) - 1), *np.percentile(100 * (g(b, m, Q) / g(a, n, R) - 1), [2.5, 97.5])
show = lambda t, v: print(f'{t:44} {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]')
for c in (0, .277, .5, .7): show(f'multiple of the luck {c}', gap(P, [z[2:] for z in S], c))
show('first half of the walks', gap(P[:28], [z[2:] for z in S[:28]], .277)); show('second half of the walks', gap(P[28:], [z[2:] for z in S[28:]], .277))
for a, b in ((0, 2), (2, 12), (12, 30), (30, 99)): show(f'slow player, locks {10 * a} to {10 * min(b, max(map(len, S)))}', gap(P, [z[a:b] for z in S if len(z) > a], .277))
print('plays a lock', sum(z[-1, 4] for z in S) / sum(10 * len(z) for z in S), 'seconds a play', sum(z[:, 5].sum() for z in S) / sum(z[-1, 4] for z in S))
