"""slips.py BATCH_RESULTS [DENSE_LEAF_RESULTS]   What each player loses by its own next lock, as a share of its rate."""
import glob, sys, re, collections
import numpy as np
ARMS = dict(a='width 16', b='width 16, walked by f', c='width 64', d='width 256', e='width 64, next averaged', f='width 256, next averaged')
rng = np.random.default_rng(5); top = {}
def boards(arm):
    B = collections.defaultdict(list)
    for f in sorted(glob.glob(sys.argv[1] + f'/slips-*/{arm}.csv')):
        for l in open(f):
            v = l.strip().split(',')
            if len(v) == 20: B[int(v[0]), int(v[1])].append([float(x) for x in v[3:]])
    # The last board of a run that hit its time limit may miss some of its first locks.
    last = {}
    for s, b in B: last[s] = max(last.get(s, -1), b)
    full = max(last.values(), default=0)
    return {k: np.array(v) for k, v in B.items() if k[1] < last[k[0]] or last[k[0]] == full}
def best(x, on=None):
    """Mean of the best row, chosen on x and paid on `on`. Row 0 is the player's own lock."""
    y = x if on is None else on; i = x.argmax(0); return (np.take_along_axis(y, i[None], 0)[0] - y[0]).mean()
def one(v, k):
    x = v[:, 1 + k::2]  # candidates by blocks
    h = np.stack([x[:, :4].mean(1), x[:, 4:].mean(1)], 1); q = x.reshape(len(x), 4, 2).mean(2)
    big, half, cross = best(x.mean(1, keepdims=True)), best(h), best(h, h[:, ::-1])
    return (half + cross) / 2, 2 * big - half, big, cross, best(q)
rates = {}
for arm in 'acdef':
    L = [l for f in glob.glob(sys.argv[1] + f'/slips-*/rate-{arm}.txt') for l in open(f) if 'rows/lock' in l]
    r = np.array([float(re.search(r'rows/lock ([\d.]+)', l)[1]) for l in L])
    if len(r): rates[arm] = r.mean(); print(f'rate {arm} {ARMS[arm]:26} {r.mean():.5f} +- {r.std(ddof=1) / len(r) ** .5:.5f} rows per lock, {100 / r.mean():.2f} pieces per 100 rows, {len(r)} runs')
rates['b'] = rates.get('a')
for arm in ARMS:
    B = boards(arm)
    if not B: continue
    seeds = np.array([k[0] for k in B]); u, at = np.unique(seeds, return_inverse=True)
    I = rng.integers(0, len(u), (4000, len(u))); n = np.bincount(at)
    for k, name in ((1, 'all locks'), (0, 'half the locks')):
        R = np.array([one(v, k) for v in B.values()]) / rates[arm] * 100
        S = np.stack([np.bincount(at, R[:, j], len(u)) for j in range(R.shape[1])], 1); boot = S[I].sum(1) / n[I].sum(1)[:, None]; c = np.percentile(boot, (2.5, 97.5), 0)
        print(f'{arm} {ARMS[arm]:26} {name:14} boards {len(B)}: slip {R[:, 0].mean():.2f}% [{c[0, 0]:.2f}, {c[1, 0]:.2f}]  extrapolated {R[:, 1].mean():.2f} [{c[0, 1]:.2f}, {c[1, 1]:.2f}]  chosen on all {R[:, 2].mean():.2f}  chosen on the other half {R[:, 3].mean():.2f} [{c[0, 3]:.2f}, {c[1, 3]:.2f}]  first locks {np.mean([len(v) for v in B.values()]):.1f}')
        if k == 1: print(f'    best rate at most {rates[arm] * (1 + R[:, 0].mean() / 100):.5f} [{rates[arm] * (1 + c[0, 0] / 100):.5f}, {rates[arm] * (1 + c[1, 0] / 100):.5f}], {100 / rates[arm] / (1 + R[:, 0].mean() / 100):.2f} pieces per 100 rows'); top[arm] = R[:, 0].mean(), c[:, 0]
G = collections.defaultdict(dict)
for f in glob.glob(sys.argv[1] + '/slips-*/games.csv'):
    for l in open(f):
        v = l.strip().split(',')
        if v[0] != 'arm': assert v[2] == '100', l; G[v[0]][int(v[1])] = int(v[3])
for f in glob.glob(sys.argv[2] + '/dense-*.csv') if len(sys.argv) > 2 else []:
    for l in open(f): v = l.split(','); G['V2 Wide 48 Net'][int(v[0])] = int(v[1])
base = G.get('V2 Wide 48 Net', {})
for arm in G:
    k = [s for s in G[arm] if s in base] if base else list(G[arm]); x = np.array([G[arm][s] for s in k], float); print(f'100L {arm:16} games {len(k)} mean {x.mean():.2f}', end='')
    if base and arm != 'V2 Wide 48 Net': d = x - [base[s] for s in k]; b = d[rng.integers(0, len(d), (4000, len(d)))].mean(1); print(f'  more than V2 Wide 48 Net {d.mean():+.2f} [{np.percentile(b, 2.5):+.2f}, {np.percentile(b, 97.5):+.2f}]', end='')
    print()
if 'f' in top and 'solo:256:48' in G:
    m = np.mean(list(G['solo:256:48'].values())); print(f'100L of f {m:.2f}: the best player needs at least about {m / (1 + top["f"][0] / 100):.2f} [{m / (1 + top["f"][1][1] / 100):.2f}, {m / (1 + top["f"][1][0] / 100):.2f}]')
