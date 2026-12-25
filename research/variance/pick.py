"""Chooses the boards of REAL.md. Usage: pick.py research/variance/results > research/variance/real/boards.csv"""
import io, contextlib, glob, sys
with contextlib.redirect_stdout(io.StringIO()): exec(open('research/variance/read.py').read())
v = half(range(m), 1)[1]; ks = sorted(B)
S = {(x[1], x[2]): l.strip() for f in glob.glob(sys.argv[1] + '/*.csv') for l in open(f) for x in [l.split(',')] if x[0] == 'S'}
for i in np.argsort(-abs(v))[:64]: print(S[ks[i]])
