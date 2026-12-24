"""Audit of #118. Usage: check.py DIR   (DIR holds w1.bin from `atlas walk`, l1.bin from `exit_value log`, capsall.bin)"""
import sys, numpy as np
D = sys.argv[1] + '/'
C = np.uint64(sum(1 << 10 * r for r in range(6)))
def canon(c):
    f = np.zeros_like(c)
    for x in range(10): f |= (c >> np.uint64(x) & C) << np.uint64(9 - x)
    return np.minimum(c, f)
b = open(D + 'capsall.bin', 'rb').read(); N = len(b) // 12
caps, cnt = np.frombuffer(b, '<u8', N), np.frombuffer(b, '<u4', N, 8 * N).astype(float)
q = cnt.cumsum() / cnt.sum()
print('100M leaves:', N, 'boards; half on', np.searchsorted(q, .5) + 1, '90%', np.searchsorted(q, .9) + 1, '99%', np.searchsorted(q, .99) + 1)
order = np.argsort(caps); s = caps[order]
def rank(c):
    i = np.minimum(np.searchsorted(s, c), N - 1); return np.where(s[i] == c, order[i], N)
leaf = canon(np.fromfile(D + 'l1.bin', np.dtype([('c', '<u8'), ('r', 'V8')]))['c']); walk = canon(np.fromfile(D + 'w1.bin', '<u8'))
for name, c in (('final boards of the search', leaf), ('boards really on the field', walk)):
    r = rank(c); u, k = np.unique(c, return_counts=True); k = np.sort(k)[::-1]
    cells = np.array([bin(x).count('1') for x in c[:20000].tolist()]).mean()
    print(f'{name}: n {len(c)}, different {len(u)}, half of this sample on {np.searchsorted(k.cumsum() / len(c), .5) + 1}, once {(k == 1).sum() / len(c):.3f}, cells {cells:.2f}')
    print('   on the first', {n: round(float((r < n).mean()), 4) for n in (7920, 10000, 60000, 100000, 173155, 1000000, N)})
    # Split-sample estimate of how many boards hold half: rank on one part, coverage on the other
    n = len(c) // 2
    for m in (n,):
        uu, kk = np.unique(c[:m], return_counts=True); o = uu[np.argsort(-kk, kind='stable')]
        for t in (1000, 7920, 30000):
            print(f'   the {t} most visited of one half hold {np.isin(c[m:], o[:t]).mean():.3f} of the other')
    print('   by quarter, first 7,920:', [round(float((x < 7920).mean()), 3) for x in np.array_split(r, 4)])
from scipy import stats
T = {'cel2': [198.79, 198.39, 199.77, 199.37], 'kn60k': [200.04, 200.69, 200.68, 200.47], 'split': [202.26, 202.27, 202.55, 203.04], 'cel4': [196.65, 196.40, 197.50, 197.07], 'half': [196.54, 197.33, 197.26, 197.51]}
for a, b in (('kn60k', 'cel2'), ('split', 'cel2'), ('half', 'cel4')):
    d = np.array(T[a]) - T[b]; m, e = d.mean(), d.std(ddof=1) / 2; h = stats.t.ppf(.975, 3) * e
    print(f'{a} - {b}: {m:+.2f} [{m - h:+.2f}, {m + h:+.2f}] p {stats.ttest_1samp(d, 0).pvalue:.3f}', d.round(2), 'means', np.mean(T[a]).round(2), np.mean(T[b]).round(2))
