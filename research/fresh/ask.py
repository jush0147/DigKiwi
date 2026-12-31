"""ask.py EVERY SKIP FILE     Boards of a fresh_play file as questions for `tastes NET FUTURES games`: from lock SKIP on, every EVERY-th, more than 20 rows left."""
import sys, json
from same import after
E, S = int(sys.argv[1]), int(sys.argv[2])
rows = [l.rstrip('\n').split('\t') for l in open(sys.argv[3])]
for v, w in zip(rows, rows[1:]):
    if v[1] == 'end' or w[1] == 'end' or int(v[1]) < S or (int(v[1]) - S) % E: continue
    o, d, n = json.loads(v[2]), json.loads(v[3]), json.loads(w[2])
    if o['remaining'] <= 20 or not o['hold']: continue
    dug = o['remaining'] - n['remaining']; g = o['garbage_rows'] - dug
    cap = after(o, d)[0][g:]
    if any(cap[6:]): continue
    print(f"{v[0]}-{v[1]}", sum(x << 10 * y for y, x in enumerate(cap[:6])), dug, v[2], sep='\t')
