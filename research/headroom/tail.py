"""tail.py FILE..     How much likelier is a finish within TARGET pieces when another player takes over at the line? From `tail`. Every group of copies gives one unbiased estimate a player;
the groups are averaged, the players compared on the same groups, and the groups drawn again for the intervals. Prints every target the groups reach."""
import sys, numpy as np
def read(files):
    G = {}
    for l in (l for f in files for l in open(f)):
        v = l.strip().split(',')
        if len(v) > 10: G.setdefault(v[0], {})[v[1]] = v
    return G
def main(files, target=156):
    G = read(files); names = [n for n in max(G.values(), key=len) if n != 'start']; keep = [g for g in G.values() if g['start'][11] == '0.0000e0' or all(n in g for n in names)]
    P = {n: np.array([[float(x) for x in g[n][11:]] if n in g else [0.] * 13 for g in keep]) for n in names}; r = np.random.default_rng(1); W = r.integers(0, len(keep), (20000, len(keep)))
    print(f'{len(keep)} groups of {len(G)}; at the line on average lock {np.mean([float(g["start"][12]) for g in keep]):.0f}, {np.mean([float(g["start"][13]) for g in keep]):.0f} rows dug; ' + '; '.join(f'{n}: {np.sum([float(g[n][6]) for g in keep if n in g]) / 3600:.1f} hours of a job, {np.mean([float(g[n][7]) for g in keep if n in g]):.2f} s a lock, another lock on {np.sum([int(g[n][8]) for g in keep if n in g]) / np.sum([int(g[n][9]) for g in keep if n in g]):.1%}, {np.mean([float(g[n][3]) for g in keep if n in g]):.1f} copies at the line count, noise {np.mean([float(g[n][10]) for g in keep if n in g]):.0f}' for n in names))
    for k in range(12, -1, -1):
        if min((P[n][:, k] > 0).sum() for n in names) < 5: break
        out = []
        for n in names: b = P[n][W, k].mean(1); out.append(f'{n.split(":")[0]} {P[n][:, k].mean():.2e} (+-{b.std() / P[n][:, k].mean():.0%}, {(P[n][:, k] > 0).sum()} groups)')
        for n in names[1:]:
            q = P[n][W, k].mean(1) / np.maximum(P[names[0]][W, k].mean(1), 1e-300); out.append(f'{n.split(":")[0]} against {names[0]} {P[n][:, k].mean() / P[names[0]][:, k].mean():.2f} times [{np.percentile(q, 2.5):.2f}, {np.percentile(q, 97.5):.2f}]')
        print(f'  <= {target - 12 + k}: ' + '; '.join(out))
if __name__ == '__main__': main([f for f in sys.argv[1:] if not f.startswith('target=')], next((int(f[7:]) for f in sys.argv[1:] if f.startswith('target=')), 156))
