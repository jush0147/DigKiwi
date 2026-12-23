"""Section 22 of LOG.md: the penalized search over nets, judges and widths, and how blind each judge is.
Usage: wall.py RESULTS   (the folder that holds wall-*/wall.csv and doubt-*/SEED.csv)"""
import sys, glob, math, random
R = sys.argv[1]
NET = {'a2.bin': '#90 窄表', 'small.bin+big.bin': '1024、256、64', 'small.bin+deep.bin': '512 三層'}
JUDGE = {'16:9:0:0:0:0:0:30': 1, '16:9:0:2:16:0:0:30': 2, '16:9:0:3:16:0:0:30': 3}
fair, raw = {}, {}
for f in glob.glob(R + '/wall-*/wall.csv'):
    for l in open(f):
        n, j, w, s, a, b, *_ = l.strip().split(',')
        fair.setdefault((n, JUDGE[j], int(w)), {})[int(s)] = float(b)
        raw.setdefault((n, JUDGE[j], int(w)), {})[int(s)] = float(a)
seeds = sorted(set.intersection(*(set(v) for v in fair.values())))
mean = lambda d, S: sum(d[s] for s in S) / len(S)


def blind(L=300):
    runs = []
    for f in sorted(glob.glob(R + '/doubt-*/9*.csv')):
        r = [list(map(float, l.split(','))) for l in open(f)]
        runs += [r[i:i + L] for i in range(0, len(r) - L + 1, L)]
    def u(rs, j):
        n = sum(map(len, rs)); m = sum(x[3 * j] for r in rs for x in r) / n
        k0 = sum((x[3 * j] - m)**2 for r in rs for x in r) / n
        for k in range(1, 9):
            p = [(x[3 * j] - m) * (y[3 * j] - m) for r in rs for x, y in zip(r, r[k:])]
            k0 += 2 * sum(p) / len(p)
        l = sum((x[3 * j + 1] + x[3 * j + 2])**2 for r in rs for x in r) / n
        return k0, l, k0 / (k0 + l)
    return runs, u


def limit(v):
    """Three widths, each three times the last: the gap to the end shrinks by one ratio."""
    a, b, c = v
    q = (c - b) / (b - a) if b != a else 9
    return c + (c - b) * q / (1 - q) if 0 < q < 0.9 else None


def main():
    runs, u = blind()
    keys = [(n, a) for n in NET for a in (1, 2, 3)]
    U = {k: u(runs, i) for i, k in enumerate(keys)}
    print(len(seeds), 'openings;', len(runs), 'runs of doubts')
    rng = random.Random(1); boot = [[rng.choice(seeds) for _ in seeds] for _ in range(2000)]
    print('net, judge | d, luck, u | fair pieces at width 20, 60, 180 (SE) | raw | infinite width')
    for n, a in keys:
        ws = [w for w in (20, 60, 180) if (n, a, w) in fair]
        v = [mean(fair[n, a, w], seeds) for w in ws]
        se = [math.sqrt(sum((fair[n, a, w][s] - m)**2 for s in seeds) / (len(seeds) - 1) / len(seeds)) for w, m in zip(ws, v)]
        end = ''
        if len(ws) == 3:
            e = limit(v)
            es = sorted(x for x in (limit([mean(fair[n, a, w], S) for w in ws]) for S in boot) if x is not None)
            end = f'{e:.1f} [{es[int(.025 * len(es))]:.1f}, {es[int(.975 * len(es))]:.1f}] {len(es)}/2000' if e else f'none ({len(es)}/2000)'
        print(f'{NET[n]:14} {a} | {U[n, a][0]:.4f} {U[n, a][1]:.4f} {U[n, a][2]:.3f} |', ' '.join(f'{x:.2f} ({y:.2f})' for x, y in zip(v, se)), '|', ' '.join(f'{mean(raw[n, a, w], seeds):.1f}' for w in ws), '|', end)
    print('steps between widths, paired over openings')
    for n, a in keys:
        ws = [w for w in (20, 60, 180) if (n, a, w) in fair]
        for x, y in zip(ws, ws[1:]):
            d = [fair[n, a, y][s] - fair[n, a, x][s] for s in seeds]; m = sum(d) / len(d)
            print(f'  {NET[n]} {a}: {x} to {y} {m:+.2f} ± {math.sqrt(sum((t - m)**2 for t in d) / (len(d) - 1) / len(d)):.2f}')
    for w in (20, 60, 180):
        k = [q for q in keys if (*q, w) in fair]
        x = [math.sqrt(U[q][2]) for q in k]
        def line(S):
            y = [mean(fair[(*q, w)], S) for q in k]; mx, my = sum(x) / len(x), sum(y) / len(y)
            b = sum((i - mx) * (j - my) for i, j in zip(x, y)) / sum((i - mx)**2 for i in x)
            return my - b * mx, b
        t = sorted(line(S)[0] for S in boot); a0, b0 = line(seeds)
        print(f'width {w}: {len(k)} judges, pieces = {a0:.1f} [{t[50]:.1f}, {t[1949]:.1f}] {b0:+.1f} sqrt(u), openings resampled only')


main()
