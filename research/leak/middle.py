"""middle.py TABLES GAMES SEED OUT PROGRAM ARGS..     Whole games of 100 holes with drawn pieces and holes. Every sixth lock while 30 to 88 holes are left becomes a line for mid.cpp. The name is game.locks. ALL=1: only the locks of every game."""
import sys, os, random, multiprocessing as M
import sim, walk
def deal(seed):
    r = random.Random(seed); q = ''; h = []
    while len(q) < 420: b = list('IOTSZJL'); r.shuffle(b); q += ''.join(b)
    while len(h) < 100:
        x = (r.randint(1, 18)) // 2
        if not h or h[-1] != x: h.append(x)
    return q, h
def game(a):
    seed, cmd = a; q, h = deal(seed); g = sim.Game([], 9, None, q, h, 100, 0); P = walk.Player(cmd); o = []
    while g.left:
        if 30 <= g.left <= 88 and g.locked % 6 == 0 and g.hand and len(g.rows) <= 6:
            b = g.at // 7 * 7; o.append(' '.join([f'{seed}.{g.locked}', walk.cap(g.rows), ''.join(map(str, h[g.dug:g.dug + g.g])), g.hand, '1', q[b:g.at + 6], str(g.at - b)]))
        r = P(g)
        if r['inputs'][0] == 'Hold' and g.hand is None: g.hand = g.q[g.at]; g.at += 1; r['inputs'] = r['inputs'][1:] or ['-']
        g.play(r)
    P.close(); return seed, g.locked, o
if __name__ == '__main__':
    sim.tables(sys.argv[1]); r = random.Random(int(sys.argv[3])); S = [r.getrandbits(48) for _ in range(int(sys.argv[2]))]
    with M.Pool(int(os.environ.get('JOBS', 4))) as p, open(sys.argv[4], 'w') as f:
        for s, n, o in p.imap(game, [(s, sys.argv[5:]) for s in S]): f.write(f'{s} {n}\n' if os.environ.get('ALL') else '\n'.join(o) + '\n'); f.flush(); print(s, n, flush=True)
