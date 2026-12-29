"""joint.py RESULTS     Luck with the leaving rule against V2 Wide 48 Net with Bound alone, hits an hour, from parts B and C. Not registered. Seconds a try from slow.txt, Luck's slow locks included; they are model times without an interval."""
import glob, sys, numpy as np
r = np.random.default_rng(1); D = {}
for name, T, net, luck in (('leave-split', 165, 34.8, 12.5), ('leave-console-165', 165, 34.8, 13.4), ('leave-console-160', 160, 31.8, 11.9)):
    P = {}
    for f in glob.glob(f'{sys.argv[1]}/{name}-*/tail.csv'):
        for l in open(f):
            v = l.strip().split(',')
            if len(v) > 14: P.setdefault(v[1].split(':')[0] + ('+leave' if v[1].endswith('+leave') else ''), {})[v[0]] = float(v[-1])
    S = sorted(P['plain']); x = np.array([[P[k][s] for s in S] for k in ('plain', 'price', 'price+leave')]); I = r.integers(0, len(S), (10000, len(S))); m = x.mean(1); M = x[:, I].mean(2)
    q = lambda v: '[%.2f, %.2f]' % tuple(np.percentile(v, [2.5, 97.5])); t = net / luck
    print(f'{name}, target {T}, {len(S)} groups: Luck / Net a game x{m[1] / m[0]:.2f} {q(M[1] / M[0])}; Luck leaving / Net with Bound an hour x{m[2] / m[0] * t:.2f} {q(M[2] / M[0] * t)}; one hit in {net / m[0] / 3600:.0f} h -> {luck / m[2] / 3600:.0f} h of play')
    D.setdefault(T, []).append((x, t, net, luck))
(x, t, _, _), (y, u, _, _) = D[165]; I, K = r.integers(0, x.shape[1], (10000, x.shape[1])), r.integers(0, y.shape[1], (10000, y.shape[1])); z = np.hstack([x[2] * t, y[2] * u]).mean() / np.hstack([x[0], y[0]]).mean(); Z = np.hstack([x[2][I] * t, y[2][K] * u]).mean(1) / np.hstack([x[0][I], y[0][K]]).mean(1); print(f'165, both parts: x{z:.2f} [%.2f, %.2f]' % tuple(np.percentile(Z, [2.5, 97.5])))
