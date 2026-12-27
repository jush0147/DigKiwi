"""grade.py HEADROOM DIR   Neon's ONCR (#234) on the boards of #212. HEADROOM: research/headroom (words.py). DIR: main.csv, check.csv, oncr.tsv, concr.tsv.
A change of mind is worth the measured cost of the lock it left minus that of the lock it took, in the same futures. Boards without a change are worth 0."""
import sys, numpy as np
sys.path.insert(0, sys.argv[1]); import words as w, hidden as h
D = sys.argv[2].rstrip('/') + '/'
def load(boards, said, tag):
    B = h.measured(D + boards); O = {}
    for l in open(D + said):
        s, t, i, j, gap, dd, f = l.split('\t'); O[s, int(t)] = int(i), int(j), float(gap), float(dd), int(f)
    print(f'{tag}: {len(B)} boards on {len({b[0] for b in B})} walks, {len(O)} with a lead below 0.2 rows, {sum(o[2] < 100 for o in O.values())} below 0.1, {sum(o[4] for o in O.values())} changes')
    assert all(b in B for b in O); return [(tag + b[0], B[b], O.get(b)) for b in B]
def diff(x, i, j): n = min(len(x[i]), len(x[j])); return (x[i][:n] - x[j][:n]).mean()
def show(name, g, rows): at, k, R = w.weigh([r[0] for r in rows]); v = np.array(w.ratio(g, np.ones(len(g)), at, k, R)) * 100 / w.PACE; print(f'{name:34} {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]   {w.RATE * (1 - 1 / (1 + v[0] / 100)):+.2f} pieces per 100 rows')
def gains(rows, th=.15, lead=100):
    g, n, out = np.zeros(len(rows)), 0, 0
    for a, (_, (s, x), o) in enumerate(rows):
        if o is None or not (o[2] < lead and o[3] > th): continue
        if min(o[:2]) < 0: out += 1; continue
        g[a] = diff(x, *o[:2]); n += 1
    return g, n, out
A, C = load('main.csv', 'oncr.tsv', 'first'), load('check.csv', 'concr.tsv', 'second')
for name, rows in (('both sets (main)', A + C), ('first set', A), ('second set', C)):
    g, n, out = gains(rows); show(name, g, rows); e = g[g != 0]; print(f'   {n} changes graded ({100 * n / len(rows):.1f}% of the boards), {out} with a lock that was not measured; each saves {g.sum() / max(n, 1):+.4f} rows, sd {e.std(ddof=1):.3f}, better in {(e > 0).mean() * 100:.0f}%')
rows = A + C; P = [(r[2][3], diff(r[1][1], *r[2][:2]), r[2][2], r[0]) for r in rows if r[2] and r[2][2] < 100 and min(r[2][:2]) >= 0]; dd, y, gap, who = map(np.array, zip(*P)); at, k, R = w.weigh(who)
r = np.corrcoef(dd, y)[0, 1]; rs = []
for q in range(2000): c = R[q][at]; mx, my = np.average(dd, weights=c), np.average(y, weights=c); rs.append((c * (dd - mx) * (y - my)).sum() / np.sqrt((c * (dd - mx) ** 2).sum() * (c * (y - my) ** 2).sum()))
print(f'\n{len(P)} close pairs graded: second lock costs {-y.mean():+.4f} rows more on average; rollouts and measured gap correlate {r:+.3f} [{np.percentile(rs, 2.5):+.3f}, {np.percentile(rs, 97.5):+.3f}]')
print('lead (thousandths) and measured gap correlate %+.3f' % np.corrcoef(gap, -y)[0, 1])
print('always the second lock'.ljust(34), end=' '); g, n, _ = gains(rows, -9); show('', g, rows)
print('other thresholds, described only')
for th in (0, .05, .1, .2, .25, .3, .4): g, n, _ = gains(rows, th); show(f'  dug {th:.2f} more, {n} changes', g, rows)
