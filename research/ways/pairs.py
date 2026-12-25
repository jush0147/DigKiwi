"""pairs.py NEW_DIR.. -- OLD_DIR..   Same seeds, game for game. Every directory holds games.csv: seed,dug,locks,..."""
import sys, numpy as np
i = sys.argv.index('--'); read = lambda ds: {l.split(',')[0]: [int(x) for x in l.split(',')[1:3]] for d in ds for l in open(d + '/games.csv')}
new, old = read(sys.argv[1:i]), read(sys.argv[i + 1:]); k = sorted(set(new) & set(old)); print(len(new), 'new games,', len(k), 'with a partner; not finished', sum(new[x][0] < 100 for x in k), 'new', sum(old[x][0] < 100 for x in k), 'old')
k = [x for x in k if new[x][0] >= 100 and old[x][0] >= 100]; a, b = (np.array([g[x][1] for x in k]) for g in (new, old)); d = a - b; rng = np.random.default_rng(1); W = rng.integers(0, len(d), (4000, len(d)))
q = np.percentile(d[W].mean(1), [2.5, 97.5]); print(f'mean {a.mean():.2f} against {b.mean():.2f}, difference {d.mean():+.2f} [{q[0]:+.2f}, {q[1]:+.2f}], per game {d.std():.1f}; best {a.min()} against {b.min()}')
for c in (165, 167, 170, 172, 175, 178): print(f'   <={c}: {(a <= c).sum()} against {(b <= c).sum()}')
