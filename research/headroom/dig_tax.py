"""dig_tax.py exam BOARDS PRICES | dig_tax.py check BOARDS WORDS MEASURED     Does it save pieces to correct V2 Wide for digging too eagerly?
hidden.py found that its word overrates digging at once by beta rows for every garbage row out of sight (8 - rows in sight, at least 0): the real gap is b x word + beta x X.
Here the lock with the least b x word + beta x X is played instead of the one with the least word, and the prices of the exam say what that saves, in percent of the pace; 95% by whole walks.
exam:  the 3,206 boards of #212 (research/even/exam/ on research/opus/even-futures); b and beta come from the other 48 walks. The effect was first seen on these boards, so this side flatters.
check: the 2,003 boards a weaker player walked to (check/, and headroom-check-* of the batch); b and beta come from the exam."""
import gzip, json, sys, numpy as np
side, *P = sys.argv[1:]; b, beta = (.780, .0205) if side == 'exam' else (.786, .022); B, A, rows, walk = {}, {}, [], []
read = lambda p: gzip.open(p, 'rt') if p.endswith('.gz') else open(p)
for l in read(P[0]): s, t, v, o = l.rstrip('\n').split('\t')[:4]; B[s, int(t)] = np.array([int(q.split(',')[2]) for q in v.split(';')]), max(0, 8 - json.loads(o)['garbage_rows'])
if side == 'check':
    for l in read(P[1]): s, t, x = l.rstrip('\n').split('\t')[:3]; A[s, int(t)] = np.nan_to_num(np.array(x.split('=')[1].split(','), float), nan=9e9)
for l in read(P[-1]):
    if side == 'check' and l.count('|') != 1: continue
    h, *r = l.strip().split('|')[0].split(';'); s, t = h.split(',')[:2]; r = [x.split(',') for x in r]; walk.append(s); k = s, int(t)
    rows.append((k, A.get(k) if side == 'check' else np.array([float(x[0]) for x in r]), [np.array(x[1:], float) / 1000 for x in r]))
w = np.unique(walk, return_inverse=True)[1]; m = w.max() + 1; R = np.random.default_rng(3).multinomial(m, np.ones(m) / m, 10000); N = np.bincount(w, minlength=m); print(side, len(rows), 'boards,', m, 'walks; b', b)
for f in (.5, 1, 1.5, 2):
    g = np.zeros(len(rows)); n = 0
    for i, (k, a, c) in enumerate(rows):
        if len(c) < 2: continue
        dig, X = B[k]; j, own = int(np.argmin(b * a + f * beta * dig * X)), int(np.argmin(a))
        if j != own: q = min(len(c[j]), len(c[own])); g[i] = (c[own][:q] - c[j][:q]).mean() / .535 * 100; n += 1
    r = (R @ np.bincount(w, g, m)) / (R @ N); print(f'  beta {f * beta:.4f}{" (measured)" if f == 1 else "":11}: another lock on {n} boards ({100 * n / len(rows):.1f}%), saves {g.mean():+.3f}% [{np.percentile(r, 2.5):+.3f}, {np.percentile(r, 97.5):+.3f}], se {r.std():.3f}')
