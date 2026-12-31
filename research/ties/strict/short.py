"""short.py SIM TABLES GAMES OUT PROGRAM ARGS..     A shipped player on the same games as strict.cpp, told only what it may see. Two ways: a whole game of 100 holes, timed at each dig, and games that are only 6, 8, 10 or 12 holes long.
SIM is the folder of sim.py (research/ruler of #380). LEFT picks other lengths. Every line: game, holes in the whole game, locks at each dig up to 12."""
import sys, os, json, subprocess, multiprocessing as M
sys.path.insert(0, sys.argv[1]); import sim
def run(a):
    line, cmd = a; i, q, h, _ = line.split(); out = []
    for left in map(int, os.environ.get('LEFT', '100 6 8 10 12').split()):
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)   # a new one for every game: it remembers the pieces of the game it is in
        s = 0 if left == 100 else 175; g = sim.Game([], min(9, left), None, q, list(map(int, h)), left, s); took = []   # 175 locks before: as many as a real game has there, and a multiple of seven for the bags
        while len(took) < min(left, 12):
            assert g.at + 6 <= len(q); p.stdin.write(json.dumps(g.see()) + '\n'); p.stdin.flush(); r = json.loads(p.stdout.readline()); assert r.get('action') == 'play', r
            if r['inputs'][0] == 'Hold' and g.hand is None: g.hand = g.q[g.at]; g.at += 1; r['inputs'] = r['inputs'][1:] or ['-']   # the first Hold takes the next piece; sim.py was only used once Hold was full
            k = g.dug; g.play(r); took += [g.locked - s] * (g.dug - k)
        out.append(f'{i} {left} ' + ','.join(map(str, took))); p.stdin.close(); p.wait()
    return out
if __name__ == '__main__':
    sim.tables(sys.argv[2])
    with M.Pool(4) as p, open(sys.argv[4], 'w') as f:
        for x in p.imap(run, [(l, sys.argv[5:]) for l in open(sys.argv[3])]): f.write('\n'.join(x) + '\n'); f.flush()
