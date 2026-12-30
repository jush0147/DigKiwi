"""compare.py FOLDER A-B=KNOWN ..     Differences between two players on the same boards, 95% intervals over whole games drawn again. KNOWN: pieces per game in whole games. x per 100: pieces per 100 holes if every hole were like these."""
import sys, random
R = random.Random(11); F = sys.argv[1]
def load(n): return {tuple(l.split()[:2]): list(map(int, l.split()[2:])) for l in open(f'{F}/{n}.f')}
P = {}; NAME = ['3 digs + finish', '2 digs + finish', '1 dig + finish', '3 digs only']
def score(x, k):
    if x[4] < 0: return None
    if k == 3: return x[4]
    d = 2 - k; return None if x[2 * d + 1] < 0 else x[2 * d] + x[2 * d + 1]
def ci(D, n=4000):
    g = {}
    for a, v in D: s = g.setdefault(a, [0, 0]); s[0] += v; s[1] += 1
    k = list(g.values()); v = []
    for _ in range(n): d = R.choices(k, k=len(k)); v.append(sum(x[0] for x in d) / sum(x[1] for x in d))
    v.sort(); return sum(x for _, x in D) / len(D), v[int(.025 * n)], v[int(.975 * n)]
for a in sys.argv[2:]:
    pair, known = a.split('='); x, y = pair.split('-')
    for n in (x, y): P.setdefault(n, load(n))
    print(f'{x} - {y}   whole games: {known}')
    for k in range(4):
        D = []; un = 0
        for b in P[x]:
            if b not in P[y]: continue
            s, t = score(P[x][b], k), score(P[y][b], k)
            if s is None or t is None: un += 1
            else: D.append((b[0], s - t))
        m, lo, hi = ci(D); sd = (sum((v - m) ** 2 for _, v in D) / len(D)) ** .5
        print('   %-16s %+.4f [%+.4f, %+.4f]  a board differs by %.2f, on %.1f%% of %d boards, %d not solved | per 100 holes %+.2f' % (NAME[k], m, lo, hi, sd, 100 * sum(v != 0 for _, v in D) / len(D), len(D), un, m * 100 / (3 - k if k < 3 else 3)))
