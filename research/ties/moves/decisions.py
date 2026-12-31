"""decisions.py SIM TABLES GAMES DRAWS OUT PROGRAM ARGS..     The player on games of six holes (GAMES: lines of ../strict/again.py; the first DRAWS draws of every start). Every line is a decision as regret.cpp reads it:
game, locks so far, holes, pieces seen (Hold first), then board above the garbage in hex, holes dug, piece in hand, Hold used (0/1), and the same four for the chosen lock before anything new is seen. SIM: folder of sim.py (research/ruler of #380)."""
import sys, json, subprocess, multiprocessing as M
sys.path.insert(0, sys.argv[1]); import sim
D = 6
def state(g): return '%x %d %s %d' % (sum(r << 10 * y for y, r in enumerate(g.rows)), g.dug, g.hand or g.q[g.at], g.hand is not None)
def run(a):
    line, cmd = a; i, q, h, _ = line.split(); p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); s = 175; g = sim.Game([], D, None, q, list(map(int, h)), D, s); out = []
    while g.dug < D:
        t = g.locked - s; seen = q[:t + 6 + (g.hand is not None)]; assert g.at + 5 == len(seen) - 1
        p.stdin.write(json.dumps(g.see()) + '\n'); p.stdin.flush(); r = json.loads(p.stdout.readline()); assert r.get('action') == 'play', r; before = state(g)
        if r['inputs'][0] == 'Hold' and g.hand is None: g.hand = g.q[g.at]; g.at += 1; r['inputs'] = r['inputs'][1:] or ['-']
        g.play(r); out.append(f'{i} {t} {h[:D]} {seen} {before} {state(g)}')
    p.stdin.close(); p.wait(); return out
if __name__ == '__main__':
    sim.tables(sys.argv[2]); L = [l for l in open(sys.argv[3]) if int(l.split()[0].split('.')[1]) < int(sys.argv[4])]
    with M.Pool(4) as p, open(sys.argv[5], 'w') as f:
        for x in p.imap(run, [(l, sys.argv[6:]) for l in L]): f.write('\n'.join(x) + '\n'); f.flush()
