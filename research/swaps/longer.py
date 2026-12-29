"""longer.py PRICED LONGER GAMES     The same boards priced after 31 locks in place of 9 (LOCKS=30), over the same first futures: does the replaced lock of #352 look worse the longer V2 Wide plays on? 95% by games."""
import sys, csv, numpy as np
def read(f):
    W = {}
    for l in open(f):
        v = l.rstrip('\n').split('\t')
        if v[3]: W.setdefault(int(v[0]), {})[v[1]] = int(v[2]), np.array([float(x) for x in v[3].split(',')]) / 1000
    return W
A, B = read(sys.argv[1]), read(sys.argv[2]); ids = sorted(i for i in A if len(A[i]) == 2 and len(B.get(i, {})) == 2)
n = min(len(B[i]['wide'][1]) for i in ids); saved = {int(g['i']): int(g['finish_saved']) / 1.83 for g in csv.DictReader(open(sys.argv[3]))}
val = lambda W, i, m: (W[i]['swap'][0] - W[i]['wide'][0]) - (W[i]['swap'][1][:m] - W[i]['wide'][1][:m])
rng = np.random.default_rng(1)
def say(x): r = rng.integers(0, len(x), (10000, len(x))); return '%+.3f [%+.3f, %+.3f]' % (x.mean(), *np.percentile(x[r].mean(1), [2.5, 97.5]))
s, l, f = (np.array([val(W, i, m).mean() for i in ids]) for W, m in ((A, n), (B, n), (A, 64))); w = np.array([saved[i] for i in ids])
print(len(ids), 'games,', n, 'futures'); print('9 locks, then the network ', say(s)); print('31 locks, then the network', say(l)); print('longer minus shorter      ', say(l - s))
print('level, Wide\'s own board   ', say(np.array([(B[i]['wide'][1][:n] - A[i]['wide'][1][:n]).mean() for i in ids]))); print('level, the new board      ', say(np.array([(B[i]['swap'][1][:n] - A[i]['swap'][1][:n]).mean() for i in ids])))
print('whole games minus longer  ', say(w - l)); print('noise of one game', np.sqrt(np.mean([val(B, i, n).var(ddof=1) / n for i in ids])).round(3), 'rows; correlation of the two prices', np.corrcoef(l, f)[0, 1].round(2))
