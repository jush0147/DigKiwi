"""The most a perfect lucky-game score of the boards after four locks could add. For every board the locks' prices are guessed from the word and the futures of step nine
(both kinds, by least squares across halves), then the part that the first four locks cannot show is dealt at random with the measured spread."""
# Run it in research/batch/results of the batch branch, where the data of step nine lie.
import sys, gzip, glob, numpy as np
T = float(sys.argv[1]); NEW = [float(x) for x in sys.argv[2].split(',')]; H = 'lucky-first-*/lucky.tsv.gz'; PACE = .535
price = lambda x: x.mean() - np.log(np.mean(np.exp(-T * (x - x.mean())))) / T
B = []
for f in sorted(glob.glob(H)):
    for l in gzip.open(f, 'rt'):
        v = l.rstrip('\n').split('\t'); L = [x.split(';') for x in v[4:]]; row = []
        if any(len(x) != 5 for x in L): continue
        if len(L) > 1:
            a = [[np.array([float(y) for y in x[1 + q].split(',')]) / 1000 if x[1 + q] else np.zeros(0) for q in (1, 3)] for x in L]
            for j in range(1, len(L)):
                if len(a[j][0]) == len(a[0][0]) == 48 and len(a[j][1]) == len(a[0][1]) == 48: row.append((float(L[j][0]), price(a[j][0]) - price(a[0][0]), price(a[j][1]) - price(a[0][1])))
        B.append(row)
D = np.array([x for r in B for x in r]); c = lambda s: (s >= .1) * 1 + (s >= .4) * 1; k = c(D[:, 0])
# The four-lock price seen, shrunk on the word: what a very patient trial would believe.
W = [np.linalg.lstsq(np.c_[D[k == i][:, 0], np.ones((k == i).sum()), D[k == i][:, 1]], D[k == i][:, 2], rcond=None)[0] for i in range(3)]
G = [np.array([W[c(x[0])] @ [x[0], 1, x[1]] for x in r]) if r else np.zeros(0) for r in B]
r = np.random.default_rng(1); base = np.mean([min(0, g.min()) if len(g) else 0 for g in G])
print(f'T {T}: {len(B)} boards; the trials themselves promise {-100 * base / PACE:.2f}%')
for new in NEW:
    more = np.mean([np.minimum(0, (g + new * r.standard_normal((400, len(g)))).min(1)).mean() if len(g) else 0 for g in G]) - base
    print(f'  a new part of {new} rows, known perfectly: {-100 * more / PACE:+.2f}% more; known half (r = 0.5): {-100 * (np.mean([np.minimum(0, (g + .5 * new * r.standard_normal((400, len(g)))).min(1)).mean() if len(g) else 0 for g in G]) - base) / PACE:+.2f}%')
