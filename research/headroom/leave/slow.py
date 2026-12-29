"""slow.py RESULTS TRACES..     Luck thinks longer on some locks, which the registered time leaves out: it takes every lock as 1 / 4 s. The time of a try with those locks at 0.90 s in place of 0.25 s, for the 1,000 ordinary
games. A lock is slow while Luck's own count (-8.370, 1.8660, 1.363) is at most 177 and at least 18 rows are left. Luck's own games run a little otherwise. Afterwards, not registered."""
import glob, json, os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); G = {}
for f in sys.argv[2:]:
    for l in open(f): s, n, i, r, c = l.strip().split(','); G.setdefault(s, (int(n), []))[1].append((int(r), float(c)))
proof = {v[0]: [int(x) or 999 for x in v[3].split()] for f in glob.glob(sys.argv[1] + '/giveup-*/games.csv') for v in (l.split(',') for l in open(f))}; AT = [159, 161, 167, 170, 172, 175]; some = [l.split(',')[0] for l in open(H + '/some.txt')]
for file, T, kept in (('rule.json', 165, .87), ('console_rule.json', 165, None), ('console_rule.json', 160, None)):
    J = json.load(open(f'{H}/{file}')); a, b, c = J['fit']; most = np.array(J['leave_above'][str(T)]); out = {}
    for more in (0, .65):
        t = [[], []]; slow = [[], []]
        for s in some:
            n, x = G[s]; r, q = np.array(x).T; i = np.arange(len(r)); over = np.flatnonzero((i + a + b * r + c * q)[:T] > most[:len(r)]); end = int(min(np.interp(T, AT, proof[s]), n, T)); at = min([end, *over[:1]]); hard = (i - 8.370 + 1.8660 * r + 1.363 * q <= 177) & (r >= 18)
            for k, e in enumerate((end, at)): slow[k].append(hard[:e].sum()); t[k].append(max(10, 2 + e / 4 + more * hard[:e].sum()))
        out[more] = [np.mean(v) for v in t]
    m = out[0][0] / out[0][1], out[.65][0] / out[.65][1]; print(f'{file} {T}: slow locks a try {np.mean(slow[0]):.1f} -> {np.mean(slow[1]):.1f}; a try {out[0][0]:.1f} -> {out[0][1]:.1f} s as registered, {out[.65][0]:.1f} -> {out[.65][1]:.1f} s with them; times more tries {m[0]:.2f} and {m[1]:.2f}' + (f'; with {kept:.0%} kept x{kept * m[0]:.2f} and x{kept * m[1]:.2f}' if kept else ''))
