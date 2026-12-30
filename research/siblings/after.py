"""After the fact, once the exam had said no.   after.py share LESSONS..       how much there was to learn inside a board on the lessons kept out, and what share was caught (errors from nets/fit.txt)
after.py split NETS DIR SLIM..   on the first walks of the exam: the nets' picks priced by the exam (48 futures, 8 locks) and by the teacher's own measure (128/44, 36 futures, 4 locks; `slim.tsv.gz` of #212)
after.py kept NETS LESSONS..     the three nets together on the lessons kept out, blocks of 200 boards drawn again"""
import sys, gzip, numpy as np, torch, learn as L
what, a = sys.argv[1], sys.argv[2:]

def nets(path):
    out = []
    for z in torch.load(path, map_location='cpu', weights_only=True):
        f = L.Net(z['n'], z['wide']); f.load_state_dict(z['net']); out.append(f.eval())
    return out

def blocks(P, n=5000):
    P = np.concatenate(P)
    return P.sum(0), np.random.default_rng(1).multinomial(len(P), np.ones(len(P)) / len(P), n) @ P

def share():
    P = []
    for f in sorted(a)[::10]:
        h, k, one, said, c = L.read(f, 4)
        s, at = L.starts(k)[:-1], np.repeat(np.arange(len(k)), k)
        c = np.minimum(c, np.minimum.reduceat(c, s)[at] + 3.)            # cut as in the learning
        c = c - (np.add.reduceat(c, s) / k[:, None])[at]
        w = .7 * said; w = w - (np.add.reduceat(w, s) / k)[at]
        left, noise = (c.mean(1) - w) ** 2, ((c - c.mean(1, keepdims=True)) ** 2).sum(1) / 12
        b = np.arange(len(k)) // 200
        P.append(np.c_[np.bincount(b, np.add.reduceat(left, s)), np.bincount(b, np.add.reduceat(noise, s)), np.bincount(b, k - 1)])
    (t, n, m), d = blocks(P)
    q = np.percentile((d[:, 0] - d[:, 1]) / d[:, 2], [2.5, 97.5])
    print(f'the word leaves {t / m:.5f}, the noise of four futures is {n / m:.5f}, to learn {(t - n) / m:.5f} [{q[0]:.5f}, {q[1]:.5f}]: sd {((t - n) / m) ** .5:.3f} rows')
    for name, x in (('a tenth of the lessons', .04548), ('three tenths', .04533), ('all, three seeds', (.04517 + .04514 + .04520) / 3), ('all, the smallest net', .04519)):
        print(f'  {name}: {(t / m - x) / ((t - n) / m):.1%} of it caught')

def split():
    X, Y, k, C, W = L.exam(a[1])[0]
    f, s = L.say(nets(a[0]), X, Y), L.starts(k)
    keys, use, T = [], [], {}
    for l in open(a[1] + '/main.csv'):
        h, *v = l.split('|')[0].split(';')
        keys.append(tuple(h.split(',')[:2])); use.append([i for i, x in enumerate(v) if float(x.split(',')[0]) <= L.GAP][:L.FAN])
    for p in a[2:]:
        for l in gzip.open(p, 'rt'):
            x, y, *r = l.rstrip('\n').split('\t')
            T[x, y] = np.array(dict(q.split('=') for q in r)['fs128:44:8:64:16@4'].split(','), float)
    g, have, rows = np.zeros((len(k), 3)), np.ones(len(k), bool), []
    for i in np.flatnonzero(k > 1):
        if keys[i] not in T:
            have[i] = False
            continue
        v, w, q = f[s[i]:s[i + 1]], Y[s[i]:s[i + 1], 0], T[keys[i]][use[i]]
        c = np.array([x.mean() if len(x) == len(C[i][0]) else np.nan for x in C[i]])
        j, b = int(np.argmin(v)), int(np.nanargmin(q))
        if j and np.isfinite(q[j] + c[j]):
            g[i, :2] = c[0] - c[j], q[0] - q[j]
        if np.isfinite(c[b]):
            g[i, 2] = c[0] - c[b]
        rows += [(w[z], v[z] - v[0], c[z] - c[0], q[z] - q[0]) for z in range(1, k[i]) if np.isfinite(c[z] + q[z])]
    def say(x):
        v = np.array(L.interval(x[have], np.array(W)[have])) * 100 / L.PACE
        return f'{v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}]'
    print(f"{have.sum()} boards\n  the nets' picks, priced by the exam     {say(g[:, 0])}\n  the nets' picks, priced by the teacher  {say(g[:, 1])}\n  the second less the first               {say(g[:, 1] - g[:, 0])}\n  the teacher's own picks (36 futures, best mean), priced by the exam {say(g[:, 2])}")
    r = np.array(rows)
    for name, m in (('all', r[:, 0] >= 0), ('word within 0.1', r[:, 0] < .1), ('0.1 to 0.3', (r[:, 0] >= .1) & (r[:, 0] < .3)), ('0.3 to 0.6', r[:, 0] >= .3)):
        z = r[m]; A = np.c_[np.ones(len(z)), z[:, 0]]
        n, c, q = (y - A @ np.linalg.lstsq(A, y, rcond=None)[0] for y in z[:, 1:].T)
        print(f'  {name}, {len(z)} locks, the word taken off: net and exam {np.corrcoef(n, c)[0, 1]:+.2f}, net and teacher {np.corrcoef(n, q)[0, 1]:+.2f}, teacher and exam {np.corrcoef(q, c)[0, 1]:+.2f}; a row said by the net is {n @ c / (n @ n):.2f} in the exam')

def kept():
    N, P = nets(a[0]), []
    for f in sorted(a[1:])[::10]:
        h, k, one, said, c = L.read(f, 4)
        s, at = L.starts(k), np.repeat(np.arange(len(k)), k)
        v = L.say(N, *L.inputs(h, at, one, said)); c = np.minimum(c, np.minimum.reduceat(c, s[:-1])[at] + 3.).mean(1)
        g = np.array([c[x] - c[x + np.argmin(v[x:y])] for x, y in zip(s, s[1:])]); b = np.arange(len(k)) // 200
        P.append(np.c_[np.bincount(b, g), np.bincount(b)])
        (t, m), d = blocks(P); q = np.percentile(d[:, 0] / d[:, 1], [2.5, 97.5])
        print(f'{int(m)} boards with a choice: saves {100 * t / m / L.PACE:+.2f}% [{100 * q[0] / L.PACE:+.2f}, {100 * q[1] / L.PACE:+.2f}] of the pace by the teacher', flush=True)

torch.set_num_threads(4)
{'share': share, 'split': split, 'kept': kept}[what]()
