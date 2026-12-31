"""walk.py TABLES GAMES HOLES OUT PROGRAM ARGS..      A player on games that are only HOLES holes long, everything it saw and did: one line a lock, in the form grade.cpp reads. sim.py is that of #380 (1f17356f).
ASK: further players, "A=1,B=2 C=3": the switches of each; they answer about the same positions and their moves follow in this order. SELF: switches of the player itself. JOBS: games at once."""
import sys, os, json, subprocess, multiprocessing as M
import sim
def cap(rows): return '/'.join(map(str, rows or [0]))
def line(tag, base, g, holes): held = g.hand is not None; return [tag, base, ''.join(map(str, holes)), ''.join(g.q[:g.at + 6]), str(g.locked - 175), str(g.dug), g.hand if held else g.q[g.at], str(int(held)), cap(g.rows)]
def step(g, r):
    """Plays the answer r and returns the move as cap:keep:dig:held."""
    if r['inputs'][0] == 'Hold' and g.hand is None: g.hand = g.q[g.at]; g.at += 1; r = dict(r, inputs=r['inputs'][1:] or ['-'])
    k = g.dug; g.play(r); held = g.hand is not None; return f"{cap(g.rows)}:{sim.NAME.index(g.hand if held else g.q[g.at])}:{g.dug - k}:{int(held)}"
def copy(g): c = sim.Game(g.rows, g.g, g.hand, g.q, g.holes, g.left, g.locked); c.at, c.dug = g.at, g.dug; return c
class Player:
    def __init__(s, cmd, env={}): s.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, env={**os.environ, **env})
    def __call__(s, g): s.p.stdin.write(json.dumps(g.see()) + '\n'); s.p.stdin.flush(); r = json.loads(s.p.stdout.readline()); assert r.get('action') == 'play', r; return r
    def close(s): s.p.stdin.close(); s.p.wait()
def start(l, D): i, q, h, _ = l.split(); h = list(map(int, h))[:D]; return i, sim.Game([], min(9, D), None, q, h, D, 175), h
def run(a):
    """All games with the same start, one after another: a position seen before is not asked about again."""
    L, D, cmd, envs = a; P = [Player(cmd, e) for e in envs]; seen = {}; o = []
    def ask(k, g):
        key = k, json.dumps(g.see())
        if key not in seen: seen[key] = P[k](g)
        return dict(seen[key])
    for l in L:
        i, g, h = start(l, D)
        while g.left:
            assert g.at + 6 <= len(g.q); s = line(i, i[:6], g, h); m = [step(copy(g), ask(k, g)) if k else None for k in range(len(P))]; m[0] = step(g, ask(0, g)); o.append(' '.join(s + m))
    for p in P: p.close()
    return '\n'.join(o)
if __name__ == '__main__':
    sim.tables(sys.argv[1]); D = int(sys.argv[3]); envs = [{}] + [dict(x.split('=') for x in e.split(',')) for e in os.environ.get('ASK', '').split()]
    if os.environ.get('SELF'): envs[0] = dict(x.split('=') for x in os.environ['SELF'].split(','))
    games = {}
    for l in open(sys.argv[2]): games.setdefault(l[:6], []).append(l)
    with M.Pool(int(os.environ.get('JOBS', 4))) as p, open(sys.argv[4], 'w') as f:
        for x in p.imap_unordered(run, [(L, D, sys.argv[5:], envs) for L in games.values()]): f.write(x + '\n'); f.flush()
