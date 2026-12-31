"""same.py DECIDE EVERY FILE..     How often V2 Wide 48 Net leaves the same board and Hold on the boards of another player (fresh_play lines), every EVERY-th lock with
more than 20 rows left. DECIDE is digkiwi-decide of main."""
import sys, json, subprocess, multiprocessing as M
G = {'I': ['1111'], 'O': ['11', '11'], 'T': ['010', '111'], 'S': ['011', '110'], 'Z': ['110', '011'], 'J': ['100', '111'], 'L': ['001', '111']}  # top row first
def cells(p, r):
    g = G[p]
    for _ in range(r % 4): g = [''.join(row[c] for row in reversed(g)) for c in range(len(g[0]))]   # clockwise
    return frozenset((len(g) - 1 - y, x) for y, row in enumerate(g) for x, v in enumerate(row) if v == '1')
def spot(d): return d['piece'], frozenset((d['row'] + y, d['column'] + x) for y, x in cells(d['piece'], d['rotation']))
def after(o, d):
    b = list(o['rows'])
    for y, x in spot(d)[1]: assert not b[y] >> x & 1, (o, d); b[y] |= 1 << x
    full = [r for r in b if r != 1023]; hand = o['current'] if d['inputs'][0] == 'Hold' else o['hold']
    return tuple(full + [0] * (20 - len(full))), hand
def ask(a):
    cmd, obs = a; p = subprocess.run([cmd, '--strategy', 'wide_v2', '--samples', '4', '--leaf'], input='\n'.join(json.dumps(o) for o in obs) + '\n', capture_output=True, text=True)
    return [json.loads(l) for l in p.stdout.splitlines()]
if __name__ == '__main__':
    n = int(sys.argv[2]); th = 4
    for f in sys.argv[3:]:
        rows = [l.rstrip('\n').split('\t') for l in open(f)]; rows = [(json.loads(v[2]), json.loads(v[3])) for v in rows if v[1] != 'end']
        rows = [x for i, x in enumerate(rows) if i % n == 0 and x[0]['remaining'] > 20 and x[0]['hold'] and x[1]['action'] == 'play']
        with M.Pool(th) as p: said = p.map(ask, [(sys.argv[1], [x[0] for x in rows[k::th]]) for k in range(th)])
        same = sum(after(o, d) == after(o, e) for k in range(th) for (o, d), e in zip(rows[k::th], said[k]))
        print(f, len(rows), f'{same / len(rows):.3f}', flush=True)
