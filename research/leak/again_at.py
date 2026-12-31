"""again_at.py TABLES WALK QUESTIONS PRICES PROGRAM ARGS..      Asks more players (ASK, as in walk.py) at the positions where the player of the walk lost something, and prints what each still loses there, times the visits, a game. A move without a price is counted apart. MISSING=file: those moves, for grade.cpp.
Positions where the player lost nothing are not asked: a player can also become worse there."""
import sys, os, json, multiprocessing as M, collections
import sim, walk
def ask(a):
    env, S, cmd = a; P = walk.Player(cmd, dict(x.split('=') for x in env.split(','))); o = []
    for k in S:
        base, holes, q, t, j, hand, held, rows = k; t, j, held = int(t), int(j), int(held); h = list(map(int, holes)); D = len(h)
        g = sim.Game([] if rows == '0' else map(int, rows.split('/')), min(9, D - j), hand if held else None, q, h, D - j, 175 + t); g.at = t + held; g.holes = h[j:]; o.append(walk.step(g, P(g)))
    P.close(); return env, o
if __name__ == '__main__':
    sim.tables(sys.argv[1]); P = {l.split()[0]: l.split()[2:-1] for l in open(sys.argv[4])}; where = {}
    for l in open(sys.argv[3]):
        a = l.split(); p = P.get(a[0])
        if p and p[0] != '-': where[tuple(a[1:9])] = float(p[0]), dict(zip(a[9:], map(float, p[1:])))
    n = collections.Counter(); games = set(); mine = {}
    for l in open(sys.argv[2]): a = l.split(); games.add(a[0]); k = tuple(a[1:9]); n[k] += 1; mine[k] = a[9]
    S = [k for k in n if k in where and where[k][1][mine[k]] > where[k][0] + 1e-7]; N = len(games); print(len(S), 'positions, itself', round(sum(n[k] * (where[k][1][mine[k]] - where[k][0]) for k in S) / N, 4)); miss = {}
    with M.Pool(int(os.environ.get('JOBS', 2))) as p:
        for env, o in p.imap(ask, [(e, S, sys.argv[5:]) for e in os.environ['ASK'].split()]):
            r = [(k, m) for k, m in zip(S, o) if m not in where[k][1]]; [miss.setdefault(k, set()).add(m) for k, m in r]
            print(f"{env:60s} {sum(n[k] * (where[k][1][m] - where[k][0]) for k, m in zip(S, o) if m in where[k][1]) / N:.4f}  unpriced {len(r)}", flush=True)
    if os.environ.get('MISSING'): open(os.environ['MISSING'], 'w').write(''.join(f"{i} {' '.join(k)} {' '.join(m)}\n" for i, (k, m) in enumerate(miss.items())))
