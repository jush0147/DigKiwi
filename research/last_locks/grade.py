"""grade.py MADE SOLVED FINISHED [NAME=FINISHED..]   The registered reading of PLAN.md."""
import sys, numpy as np
W = lambda r: np.exp(-((165 - 12 - 8.126 + 1.8588 * r - 183.1) ** 2) / 2 / (.2073 * (100 - r))); TIMES = 10000
made = [l.split() for l in open(sys.argv[1])]; solved = {l.split()[0]: l.split() for l in open(sys.argv[2])}; took = {l.split()[0]: int(l.split()[1]) for l in open(sys.argv[3])}; assert all(took[i] == int(s[8]) for i, s in solved.items())
key = lambda i: (i.split(':')[0], int(i.split(':')[1])); games = sorted({key(m[0])[0] for m in made}); at = {g: k for k, g in enumerate(games)}; rows = sorted({key(m[0])[1] for m in made}, reverse=True)
N = np.zeros((len(games), len(rows))); V = np.zeros((len(games), len(rows), 3)); cut = 0; lost = []
for m in made:
    g, r = key(m[0]); i, j = at[g], rows.index(r); N[i, j] += 1
    if m[1] == 'dead': continue
    s = solved[m[0]]; n, some, best = int(s[3]), int(s[4]), s[5]; cut += best == 'cut'; best = some if best == 'cut' else int(best); a = took[m[0]]; assert a <= best or s[5] == 'cut', (s, a); V[i, j] += np.array([a, best, some]) / n
    if a < best: lost.append((m[0], s[1], s[2], a, best, some, n))
w = np.array([W(r) for r in rows]); w /= w.sum(); rng = np.random.default_rng(1); D = rng.multinomial(len(games), np.ones(len(games)) / len(games), TIMES)
print(f'{len(games)} games, {len(made)} futures, {len(solved)} boards solved, {sum(x[4] != "0" for x in solved.values())} with a chance, {cut} cut short')
for j, r in enumerate(rows): a, b, c = V[:, j].sum(0) / N[:, j].sum(); print(f'  {r:2} rows at twelve locks: weight {w[j]:.3f}, {int(N[:, j].sum())} futures, in time: Luck {a:.3%}, best {b:.3%}, all-seeing {c:.3%}')
p = ((V.sum(0) / N.sum(0)[:, None]) * w[:, None]).sum(0); P = ((np.einsum('to,ojk->tjk', D, V) / (D @ N)[..., None]) * w[:, None]).sum(1)
for name, a, b in (('MAIN: Luck / best', 0, 1), ('best / all-seeing', 1, 2)): x = P[:, a] / P[:, b]; lo, hi = np.percentile(x, [2.5, 97.5]); print(f'{name}: {p[a] / p[b]:.4f} [{lo:.4f}, {hi:.4f}]')
x = P[:, 0] / P[:, 1]; lo, hi = np.percentile(x, [2.5, 97.5]); print('at the ceiling' if 1 - lo < .03 else 'worth a solver' if 1 - hi > .02 else 'in between')
sec = np.array([float(s[7]) for s in solved.values()]); print(f'solver, one thread: median {np.median(sec):.2f} s, 95% {np.percentile(sec, 95):.1f} s, longest {sec.max():.0f} s')
print(f'{len(lost)} boards where Luck does less than the best (locks, rows, Luck, best, all-seeing, orders):'); [print('   ', *x) for x in lost]
