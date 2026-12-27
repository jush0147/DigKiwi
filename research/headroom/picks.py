"""picks.py DIR   For a judge that never uses our nets: the measured boards where 36 futures of four locks, weighed with V2 Wide's own word as in `fair.py`,
prefer another lock. Writes picks.tsv.gz (seed, lock, own lock, preferred lock as `headroom_boards` writes them, observation). What the 48 futures of
eight locks say about these pairs is the prediction; they took no part in the choice except for the line that weighs, fitted on other walks."""
import sys, os, gzip, io, contextlib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()): import fair as f
T = {b: (x['fw1@4'], x['sw1@4'] / 6) for b, x in f.F.items()}; P = [f.fit(T, np.flatnonzero(f.fold != q)) for q in range(5)]; at = {b: i for i, b in enumerate(f.keys)}; g, names = [], []
out = gzip.GzipFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'picks.tsv.gz'), 'wb', mtime=0)
for l in open(f.S + 'many.tsv'):
    s, t, v, o = l.rstrip('\n').split('\t'); b = s, int(t); v = v.split(';')
    if b not in T: continue
    said, x = f.B[b]; q = T[b][0] - T[b][0][0]; m = [0.]
    for j in range(1, len(said)):
        L, c = P[f.fold[at[b]]][f.cls(said[j])]; p = np.polyval(L, said[j]); m.append(p + np.polyval(c, q[j] - p) if np.isfinite(q[j]) and len(x[j]) == 48 else np.inf)
    j = int(np.argmin(m))
    if j: out.write('\t'.join([s, t, v[0], v[j], o + '\n']).encode()); g.append((x[0] - x[j]).mean()); names.append(s)
out.close(); g = np.array(g); t, k, R = f.w.weigh(names)
print(f'{len(g)} of {len(f.B)} boards; in 48 other futures of eight locks the preferred lock is better by %.4f [%.4f, %.4f] rows a board' % f.w.ratio(g, np.ones(len(g)), t, k, R))
