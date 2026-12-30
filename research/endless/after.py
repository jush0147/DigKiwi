"""after.py FILE..     Looked at after the result: how steady the numbers are when only a share `beta` of the luck is taken off. Any share is fair on average, since the luck is zero on average; 95% by drawing whole processes again."""
import sys, numpy as np
P = []
for f in sys.argv[1:]:
    r = [l.split(',') for l in open(f) if l.endswith('\n')]; names = ('plain', 'trial', 'luck'); n = min(sum(x[0] == k for x in r) for k in names)
    P.append([np.array([[float(z) for z in x[1:3]] for x in r if x[0] == k][:n]).sum(0) for k in names])
P = np.array(P); S = np.einsum('wp,pjk->wjk', np.random.default_rng(1).multinomial(len(P), np.ones(len(P)) / len(P), 40000), P)
rate = lambda s, j, b: s[..., j, 0] - b * s[..., j, 1]
for j, k in ((1, 'trial'), (2, 'luck')):
    for b in (0, .25, .5, .75, 1):
        x = 100 * (rate(S, j, b) / rate(S, 0, b) - 1); print(f'{k:5s} minus plain, {b:.2f} of the luck off: {100 * (rate(P.sum(0), j, b) / rate(P.sum(0), 0, b) - 1):+.3f}% [{np.percentile(x, 2.5):+.3f}, {np.percentile(x, 97.5):+.3f}], error {x.std():.3f}')
