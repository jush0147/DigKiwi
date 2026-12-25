"""evaluation.py BATCH_RESULTS   The same improvement as in #138, the value of #90 on or off, in endless lucky games. Frozen before the run."""
import contextlib, glob, io, re, sys
import numpy as np
with contextlib.redirect_stdout(io.StringIO()): exec(open(__file__.replace('evaluation.py', 'kept.py')).read())
gp = np.array([float(re.search(r'rows/lock ([\d.]+)', l)[1]) for f in glob.glob(sys.argv[1] + '/plainlucky-*/rate-p.txt') for l in open(f)]); D = {}
for f in glob.glob(sys.argv[1] + '/plainlucky-*/lucky.txt'):
    for l in open(f): v = l.split()[1].split(','); D.setdefault(float(v[1]), []).append(float(v[4]))
print(f'p width 256, next averaged, no learned value: plain rate {gp.mean():.5f} ({len(gp)} runs); g is faster by {100 * (1 - gp.mean() / G["g"].mean()):.2f}%'); bp = draw(gp)
for t in T:
    x = np.array(D[t]); c = kept(None, t, bp, B['g'], draw(x), H['g', t]); print(f'   theta {t}: growth {x.mean():.5f} +- {x.std(ddof=1) / len(x) ** .5:.5f}, kept {kept(None, t, gp.mean(), G["g"].mean(), x.mean(), L["g", t].mean()):.2f} [{np.percentile(c, 2.5):.2f}, {np.percentile(c, 97.5):.2f}]')
