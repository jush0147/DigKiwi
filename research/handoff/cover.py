"""cover.py WALK..     How much of new play a list of the K most common boards covers. The list comes from half of the walks and is tried on the other half, both ways round. Only cells above the garbage; mirror images are one."""
import collections, itertools, sys, numpy as np
flip = lambda c: sum(((c >> (10 * r + x)) & 1) << (10 * r + 9 - x) for r in range(6) for x in range(10))
W = [[(int(d), min(int(c), flip(int(c)))) for _, d, c in (l.split('\t') for l in open(f)) if int(c) < 1 << 60] for f in sys.argv[1:]]; print(len(W), 'walks,', sum(map(len, W)), 'boards')
for what, pick in (('after every lock', lambda w: [c for _, c in w]), ('after every ninth row dug', lambda w: [c for k, (c, d) in enumerate(((c, d) for d, c in w if d)) if k % 9 == 8])):
    B = [pick(w) for w in W]; n = collections.Counter(c for b in B for c in b); N = sum(n.values()); print(f'\n{what}: {N} boards, {len(n)} different, new to the rest {sum(v == 1 for v in n.values()) / N:.1%}'); half = list(itertools.combinations(range(len(W)), len(W) // 2)); half = half[:: max(1, len(half) // 20)]
    for K in (10, 100, 1000, 8000, 10 ** 9):
        got = []
        for h in half: m = collections.Counter(c for i in h for c in B[i]); top = {c for c, _ in m.most_common(K)}; test = [c for i in range(len(W)) if i not in h for c in B[i]]; got.append((sum(c in top for c in test) / len(test), len(top)))
        g = np.array(got); print(f'  the {int(g[:, 1].mean())} most common cover {g[:, 0].mean():.1%} of new boards ({g[:, 0].min():.1%} to {g[:, 0].max():.1%})')
# The handoffs are boards right after a dig, so the list may come from all of those. Then: how many of ten handoffs in a row are on the list.
B = [[c for d, c in w if d] for w in W]; print('\nright after any dig:', sum(map(len, B)), 'boards; ten handoffs, nine digs apart, all on the list'); half = list(itertools.combinations(range(len(W)), len(W) // 2)); half = half[:: max(1, len(half) // 20)]
for K in (100, 1000, 8000, 10 ** 9):
    got = []
    for h in half:
        top = {c for c, _ in collections.Counter(c for i in h for c in B[i]).most_common(K)}; T = [np.array([c in top for c in B[i]]) for i in range(len(W)) if i not in h]; run = np.concatenate([np.stack([t[9 * k: len(t) - 81 + 9 * k] for k in range(10)]).sum(0) for t in T]); got.append((np.concatenate(T).mean(), len(top), (run == 10).mean(), (run >= 8).mean(), run.std()))
    g = np.array(got).mean(0); print(f'  the {g[1]:.0f} most common cover {g[0]:.1%} (chance alone, ten in a row {g[0] ** 10:.1e}); ten of ten {g[2]:.1e}, eight or more {g[3]:.2%}; spread {g[4]:.2f} against {(10 * g[0] * (1 - g[0])) ** .5:.2f} if independent')
