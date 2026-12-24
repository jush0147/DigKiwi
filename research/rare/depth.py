"""The reading of DEPTH.md. Usage: depth.py research/rare/depth [the older plain files (up to 163), the older narrow files (up to 161), as quoted patterns]"""
import glob, os, sys
import numpy as np

HERE, SHOW = sys.argv[1], range(155, 162)

def group(path): return [float(x) for x in open(path).read().strip().split(',')[5:]]

def fresh(who):
    out = []                                                      # the finished groups from the top of the list, up to the first missing one
    for line in open(f'{HERE}/seeds.txt'):
        name, seed = line.split()
        if name != who: continue
        path = f'{HERE}/{who}/{seed}.txt'
        if not os.path.exists(path): break
        out.append(group(path))
    print(f'{who}: {len(out)} groups read, {len(glob.glob(f"{HERE}/{who}/*.txt"))} finished')
    return np.array(out)

def draws(X, rng): return X[rng.integers(0, len(X), (10000, len(X)))].mean(1)

def show(name, value, sample):
    lo, hi = np.nanpercentile(sample, [2.5, 97.5]); print(f'  {name}: {value:.2f} [{lo:.2f}, {hi:.2f}]'); return lo, hi

def compare(P, N, title):
    print(title); rng = np.random.default_rng(1); at = lambda t: t - 141
    p, n = P.mean(0), N.mean(0); dp, dn = draws(P, rng), draws(N, rng); ok = {}
    with np.errstate(all='ignore'):
        for t in SHOW:
            e = [X[:, at(t)].std(ddof=1) / len(X) ** .5 / X[:, at(t)].mean() if X[:, at(t)].any() else np.nan for X in (P, N)]
            ok[t] = max(e) <= .4
            print(f'  <={t}: plain {p[at(t)]:.2e} ({e[0]:.0%}, {np.count_nonzero(P[:, at(t)])} groups) narrow {n[at(t)]:.2e} ({e[1]:.0%}, {np.count_nonzero(N[:, at(t)])} groups){"" if ok[t] else "  not judged"}')
        for t in SHOW:
            if p[at(t)] > 0: show(f'R{t}', n[at(t)] / p[at(t)], dn[:, at(t)] / dp[:, at(t)])
        T = lambda p, n: np.log(n[..., at(159)] / p[..., at(159)]) - np.log(n[..., at(160)] / p[..., at(160)])
        show('T = ln R159 - ln R160', T(p, n), T(dp, dn))
        S = lambda p: (p[..., at(161)] / p[..., at(160)]) ** .86
        show('S160, a shift of 0.86 pieces', S(p), S(dp)); show('R160 / S160', n[at(160)] / p[at(160)] / S(p), dn[:, at(160)] / dp[:, at(160)] / S(dp))
    return ok

P, N = fresh('plain'), fresh('narrow')
if min(len(P), len(N)) < 12: print('fewer than 12 groups on a side: not judged')
compare(P, N, 'new groups only')
if len(sys.argv) > 2:                                             # new and old together: listed, not judged
    def older(pattern, top):                                      # an older file ends at `top`; its bounds overlap 141..161 only in part
        X = np.array([group(f) for f in sorted(glob.glob(pattern))]); out = np.zeros((len(X), 21)); cut = top - 161
        out[:, cut:] = X[:, :21 - cut]; print(f'{len(X)} older groups from {pattern}'); return out
    compare(np.vstack([P, older(sys.argv[2], 163)]), np.vstack([N, older(sys.argv[3], 161)]), 'new and old together, not judged')
