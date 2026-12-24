"""again.py BATCH_RESULTS   The repeat of arm f with a fixed number of boards, by the same rule as slips.py. Frozen before the run."""
import sys, os, re
here = os.path.dirname(os.path.abspath(__file__)); src = open(here + '/slips.py').read().split('rates = {}')[0]
exec(src); rate = .53202; old = boards('f')
exec(src.replace("/slips-*/", "/slipsfixed-*/")); new = boards('f')
def report(name, B):
    seeds = np.array([k[0] for k in B]); u, at = np.unique(seeds, return_inverse=True); I = rng.integers(0, len(u), (4000, len(u))); n = np.bincount(at)
    for k, part in ((1, 'all locks'), (0, 'half the locks')):
        r = np.array([one(v, k)[0] for v in B.values()]) / rate * 100; S = np.bincount(at, r, len(u)); c = np.percentile(S[I].sum(1) / n[I].sum(1), (2.5, 97.5)); m = r.mean()
        print(f'{name:9} {part:14} seeds {len(u)} boards {len(B)}: slip {m:.2f}% [{c[0]:.2f}, {c[1]:.2f}]' + (f'  100L limit at least about {185.36 / (1 + m / 100):.2f} [{185.36 / (1 + c[1] / 100):.2f}, {185.36 / (1 + c[0] / 100):.2f}]' if k else ''))
report('first', old)
if new: report('repeat', new); report('together', {**old, **new})
