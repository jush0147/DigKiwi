"""long.py PLAYED.tsv SCORES.txt     Where player and deadline count disagree: what the higher-scoring lock costs more than the player's own, in rows of the whole game. See PLAN.md, step two."""
import sys, re, collections, numpy as np
S = {tuple(l.split()[:2]): list(map(float, l.split()[2:])) for l in open(sys.argv[2])}; R = {}
for l in open(sys.argv[1]):
    p = l.rstrip('\n').split('\t'); e = {int(m[1]): np.array([float(x) for x in m[2].split(',')]) for q in p[2:] if (m := re.match(r'e.*@(\d+)=(.*)', q))}
    f = {int(m[1]): [float(x) for x in m[2].split(',')] for q in p[2:] if (m := re.match(r'f.*@(\d+)=(.*)', q))}; R[p[0], p[1]] = e[1] - e[0], {d: v[1] - v[0] for d, v in f.items()}
g = np.random.default_rng(1); G = collections.defaultdict(list)
for (k, h), (d, _) in R.items(): G[k].append(d.mean())
def ci(G): v = list(G.values()); B = [np.concatenate([v[i] for i in g.integers(0, len(v), len(v))]).mean() for _ in range(20000)]; return f'{np.concatenate(v).mean():+.3f} [{np.percentile(B, 2.5):+.3f}, {np.percentile(B, 97.5):+.3f}]'
print(f'{len(R)} boards of {len(G)} decisions, {len(next(iter(R.values()))[0])} futures: the higher-scoring lock costs {ci(G)} rows more; player right on {sum(d.mean() > 0 for d, _ in R.values())}')
z = {k: d.mean() / (d.std(ddof=1) / len(d) ** .5) for k, (d, _) in R.items()}; print(f'beyond two standard errors: player right {sum(x > 2 for x in z.values())}, count right {sum(x < -2 for x in z.values())}')
D = sorted(next(iter(R.values()))[1]); print('by locks played on:', ' '.join(f'{d}:{np.mean([r[1][d] for r in R.values()]):+.3f}' for d in D))
big = {k for k in R if S[k][1] - S[k][0] >= 10}; H = collections.defaultdict(list); [H[k[0]].append(R[k][0].mean()) for k in big]; print(f'score at least 10 apart, {len(big)} boards: {ci(H)}')
said = np.array([S[k][2] for k in R]); real = np.array([R[k][0].mean() for k in R]); print(f'player said {said.mean():+.3f}, correlation with the play-outs {np.corrcoef(said, real)[0, 1]:.2f}')
for k in sorted(R, key=lambda k: z[k])[:8]: print('  most against the player:', *k, f'scores {S[k][0]:.0f} and {S[k][1]:.0f}, {R[k][0].mean():+.3f} rows ({z[k]:+.1f} se), player said {S[k][2]:+.3f}')
