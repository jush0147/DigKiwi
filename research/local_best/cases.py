"""The positions where V2 Wide's own first lock is not one of the locally best ones, as input for the tool `settle`.
cases.py ASTRA > cases.txt      ASTRA is a checkout of 434dbc0d (research/astra1/stop-search)."""
import sys
sys.argv.insert(1, sys.argv.pop(1))
from agree import sets, geometry
P = 'IOTSZJL'
def after(o, piece, cells):
    g = o['garbage_rows']
    rows = [0] + o['rows'][g:g + 8]
    for y, x in cells: rows[y + 1] |= 1 << x
    dig = any(y < 0 for y, x in cells)
    rows = [r for r in rows[1:] if r != 1023]
    hold = o['current'] if piece == o['hold'] and piece != o['current'] else o['hold']
    return f"{sum(r << 10 * i for i, r in enumerate(rows))}:{P.index(hold)}:{int(dig)}"
if __name__ == '__main__':
    for n, (d, get, pos) in sets.items():
        for i, t in pos:
            m = d.get((i, t))
            if not m: continue
            x = get(i, t); o, q = x['observation'], x['decision']; g = o['garbage_rows']
            k = (q['piece'], frozenset((a + q['row'] - g, b + q['column']) for a, b in geometry(q['piece'], q['rotation'])))
            best = max(v[1] for v in m.values()); top = max(v[2] for v in m.values()); s = m.get(k, (0, 0, 0))
            if s[0] >= top or s[1] >= best: continue
            good = [after(o, *y) for y, v in m.items() if v[1] == best]
            print(f"{n}-{i}-{t}", g, o['remaining'], o['locked'], o['hold'] + o['current'] + ''.join(o['next']), *o['rows'], after(o, *k), *good)
            print(f"{n}-{i}-{t}", s[1], best, k[0], 'digs' if any(y < 0 for y, _ in k[1]) else 'paves', [(y[0], 'digs' if any(a < 0 for a, _ in y[1]) else 'paves') for y, v in m.items() if v[1] == best], file=sys.stderr)
