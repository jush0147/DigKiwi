"""end.py TABLES GAMES SEED OUT PROGRAM ARGS..     Whole games of 100 holes, new pieces and holes. The shipped player plays until FROM holes are left; from there every player of ASK (as in walk.py) finishes the same game with the same later pieces.
OUT: seed, locks at the split, then the locks of the whole game of the shipped player and of each other. OUT.walk: every position of the shipped player with at most HOLES left, with the moves of all, for grade.cpp. Seeds are written before the first game."""
import sys, os, random, json, multiprocessing as M
import sim, walk, middle
FROM = int(os.environ.get('FROM', 12)); HOLES = int(os.environ.get('HOLES', 6))
def go(g, P):
    r = P(g)
    if r['inputs'][0] == 'Hold' and g.hand is None: g.hand = g.q[g.at]; g.at += 1; r = dict(r, inputs=r['inputs'][1:] or ['-'])
    k = g.dug; g.play(r); return f"{walk.cap(g.rows)}:{sim.NAME.index(g.hand)}:{g.dug - k}:1" if g.hand else ''
def finish(g, P):
    while g.left: go(g, P)
    return g.locked
def game(a):
    seed, cmd, envs = a; q, h = middle.deal(seed); g = sim.Game([], 9, None, q, h, 100, 0); P = [walk.Player(cmd, e) for e in envs]; o = []; b = None
    while g.left > FROM: go(g, P[0])
    split = g.locked; out = [finish(walk.copy(g), p) for p in P[1:]]; P2 = [walk.Player(cmd, e) for e in envs[1:]] if HOLES else []
    while g.left:
        if g.left <= HOLES:
            if b is None: b = g.at // 7 * 7 - 7
            s = [str(seed), str(seed), ''.join(map(str, h[100 - HOLES:])), q[b:g.at + 6], str(g.at - b - 1), str(g.dug - 100 + HOLES), g.hand, '1', walk.cap(g.rows)]; m = [go(walk.copy(g), p) for p in P2]; s.append(go(g, P[0])); o.append(' '.join(s + m))
        else: go(g, P[0])
    for p in P + P2: p.close()
    return ' '.join(map(str, [seed, split, g.locked, *out])), '\n'.join(o)
if __name__ == '__main__':
    sim.tables(sys.argv[1]); r = random.Random(int(sys.argv[3])) if sys.argv[3] != 'new' else random.SystemRandom(); S = [r.getrandbits(48) for _ in range(int(sys.argv[2]))]; envs = [{}] + [dict(x.split('=') for x in e.split(',')) for e in os.environ.get('ASK', '').split()]
    open(sys.argv[4] + '.seeds', 'w').write('\n'.join(map(str, S)) + '\n')
    with M.Pool(int(os.environ.get('JOBS', 4))) as p, open(sys.argv[4], 'w') as f, open(sys.argv[4] + '.walk', 'w') as w:
        for x, y in p.imap_unordered(game, [(s, sys.argv[5:], envs) for s in S]): f.write(x + '\n'); f.flush(); w.write(y + '\n' if y else ''); w.flush()
