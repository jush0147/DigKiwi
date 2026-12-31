"""ask.py SIM TABLES GAMES REG VARIANT.. -- PROGRAM ARGS..     The wrong decisions of REG (regret.cpp) asked again. A VARIANT is "NAME=n,NAME=n" for the environment of the player, "-" for none. The player sees the same game up to there.
Same boards once. Prints the difference it cost, and for every variant whether it plays the same lock (=), one of the best (+) or another one (?)."""
import sys, json, os, subprocess, multiprocessing as M
sys.path.insert(0, sys.argv[1]); import sim, decisions
def talk(cmd, env): return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, env={**os.environ, **env})
def say(p, o): p.stdin.write(json.dumps(o) + '\n'); p.stdin.flush(); return json.loads(p.stdout.readline())
def play(g, r):
    if r['inputs'][0] == 'Hold' and g.hand is None: g.hand = g.q[g.at]; g.at += 1; r['inputs'] = r['inputs'][1:] or ['-']
    g.play(r)
def ask(a):
    line, t, cost, best, mine, V, cmd = a; i, q, h, _ = line.split(); fresh = lambda: sim.Game([], 6, None, q, list(map(int, h)), 6, 175); p = talk(cmd, {}); g = fresh(); told = []; done = []
    for n in range(t + 1): told.append(g.see()); r = say(p, told[-1]); done.append(json.loads(json.dumps(r))); play(g, r)
    p.stdin.close(); out = []
    for v in V:
        p = talk(cmd, dict(x.split('=') for x in v.split(',') if '=' in x)); g = fresh()
        for n in range(t + 1): r = say(p, told[n]); play(g, r if n == t else json.loads(json.dumps(done[n])))
        p.stdin.close(); c, j, hand, _ = decisions.state(g).split(); s = f'{c},{j},{hand}'; out.append('=' if s == mine else '+' if s in best else '?')
    return i, t, cost, bool(best), out
if __name__ == '__main__':
    sim.tables(sys.argv[2]); G = {l.split()[0]: l for l in open(sys.argv[3])}; cut = sys.argv.index('--'); V, cmd = sys.argv[5:cut], sys.argv[cut + 1:]; W = {}; seen = {}
    for l in open(sys.argv[4]):
        x = l.rstrip('\n').split(' ', 3)
        if len(x) < 3 or x[2].count(',') < 6 or ',-,' in x[2] or float(x[2].split(',')[4]) < 1e-6: continue
        lo = [y.split(':') for y in x[3].split()] if len(x) > 3 and x[3] != '?' else []; b = float(x[2].split(',')[2]); W[x[0], int(x[1])] = (float(x[2].split(',')[4]), [y[0].lstrip('*') for y in lo if float(y[1]) < b + 1e-4], next((y[0][1:] for y in lo if y[0][0] == '*'), ''))
    lines = {tuple(l.split()[:2]): l.split()[1:] for l in open(os.environ['DECISIONS'])}
    for k, v in W.items():
        d = lines[k[0], str(k[1])]; mine = ','.join(d[7:10]); u = tuple(d)
        if u not in seen or (v[1] and not seen[u][3]): seen[u] = (G[k[0]], k[1], v[0], v[1], mine, V, cmd)
    with M.Pool(4) as p: R = p.map(ask, sorted(seen.values(), key=lambda x: -x[2]))
    for i, t, c, known, o in R: print(i, t, f'{c:.3f}', 'list' if known else 'no list', *o)
    print(len(R), 'different wrong decisions;', *(f'{v}: same {sum(r[4][z] == "=" for r in R)}, best {sum(r[4][z] == "+" for r in R)} of {sum(r[3] for r in R)}, other {sum(r[4][z] == "?" for r in R)};' for z, v in enumerate(V)))
