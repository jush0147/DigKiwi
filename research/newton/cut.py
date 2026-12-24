"""cut.py BATCH_RESULTS   Does stopping at a time limit bias the slip of arm f? Cut the finished arms the same way. Written after the results were seen."""
import sys, os, io, contextlib
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); src = open(here + '/slips.py').read().split('rates = {}')[0]
sys.argv = [sys.argv[0], sys.argv[1]]; exec(src)
rng = np.random.default_rng(6)
import collections
F = boards('f'); job = collections.Counter((k[0] - 6000000) // 100 for k in F); per = sum(x for x in job.values() if x > 20) / sum(x > 20 for x in job.values()) / 4
print(f'f: {len(F)} boards by job {dict(job)}, {per:.0f} per process in the long ones')
for arm in 'abcde':
    B = boards(arm); S = {}
    for (s, b), v in B.items(): S.setdefault(s, []).append((b, len(v), one(v, 1)[0]))
    S = {s: sorted(x) for s, x in S.items() if len(x) == max(map(len, S.values()))}
    allm = np.mean([r for x in S.values() for *_, r in x]); k = list(S); cost = lambda n: 0.02 + (n if n > 1 else 0); mean_cost = np.mean([cost(n) for x in S.values() for _, n, _ in x]); out = []
    for _ in range(1000):
        got = []
        for _ in range(24):
            t, line = 0, [y for s in rng.choice(k, 4) for y in S[s]]
            for b, n, r in line:
                t += cost(n)
                if t > mean_cost * (per + .5): break
                got.append(r)
        out.append((np.mean(got), len(got)))
    o = np.array(out); print(f'{arm}: full seeds {len(k)}  cut like f: {o[:, 0].mean() / allm:.3f} of the full slip ({o[:, 1].mean():.0f} boards)')
