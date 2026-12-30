"""play.py TABLES GAMES STEP PROGRAM OUT NAME ARGS..     A player digs three holes from every STEP-th lock of the published games; it is told only what it may see. One line per board: game, lock, locks at the first, second and third dig,
and for each of these the rows above the garbage, Hold, the pieces still to come and the next five holes."""
import sys, os, json, subprocess, multiprocessing as M
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import sim
def boards(folder, step):
    B = []
    for g, (O, A, q, at, H) in enumerate(sim.games(folder)):
        for t in range(6, len(O), step):
            o = O[t]; d = 100 - o['remaining']
            if o['hold'] is None or d + 8 > 100 or at[t] + 26 > len(q): continue
            r = o['rows'][o['garbage_rows']:]
            while r and not r[-1]: r.pop()
            B.append((g, t, r, o['garbage_rows'], o['hold'], q[at[t]:], H[d:], o['remaining'], o['locked']))
    return B
def run(a):
    B, cmd = a; p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); out = []
    for b in B:
        g = sim.Game(*b[2:]); took, ends = [], []
        while len(took) < 3:
            if g.at + 6 > len(g.q): break
            p.stdin.write(json.dumps(g.see()) + '\n'); p.stdin.flush(); r = json.loads(p.stdout.readline())
            if r.get('action') != 'play': break
            k = g.dug; g.play(r)
            if g.dug > k: took.append(g.locked - b[8]); ends.append(' '.join(['/'.join(map(str, g.rows or [0])), g.hand + ''.join(g.q[g.at:][:40]), ''.join(map(str, g.holes[g.dug:g.dug + 5]))]))
        out.append(' '.join([str(b[0]), str(b[1])] + (list(map(str, took)) + ends if len(took) == 3 else ['-'])))
    p.stdin.close(); p.wait(); return out
if __name__ == '__main__':
    sim.tables(sys.argv[1]); B = boards(sys.argv[2], int(sys.argv[3])); cmd = [sys.argv[4]] + sys.argv[7:]
    c = [B[i:i + 25] for i in range(0, len(B), 25)]; n = int(os.environ.get('FIRST', 10 ** 9)); c = c[:n]
    with M.Pool(4) as p, open(sys.argv[5] + '/' + sys.argv[6], 'w') as f:
        for x in p.imap(run, [(b, cmd) for b in c]): f.write('\n'.join(x) + '\n')
