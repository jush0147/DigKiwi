"""replay.py STATES.json..   Lines for `versus` from recorded 100L games decoded by jstris-replay-reconstructor. Only what the player could see goes in."""
import json, sys, os
for f in sys.argv[1:]:
    x = json.load(open(f)); name = os.path.basename(os.path.dirname(f)); S = [s['observable_state'] | {'left': s['observable_state'].get('lines_remaining', s.get('lines_remaining')), 'g': s['observable_state'].get('garbage_height', s.get('garbage_height'))} for s in x]
    def see(o):
        rows = [sum(1 << c for c, v in enumerate(r) if v) for r in reversed(o['board'])]
        assert all(any(v == 8 for v in r) for r in list(reversed(o['board']))[:o['g']])
        return rows, sum(r << 10 * y for y, r in enumerate(rows[o['g']:][:6]))
    for i, (o, n) in enumerate(zip(S, S[1:])):
        rows, _ = see(o); dug = o['left'] - n['left']
        if o['hold_piece'] is None or dug > 1: print('skip', name, i, dug, file=sys.stderr); continue
        print(f'{name}-{i}', see(n)[1], dug, json.dumps(dict(current=o['active_piece'], garbage_rows=o['g'], hold=o['hold_piece'], locked=i, next=o['visible_previews'], remaining=o['left'], rows=rows)), sep='\t')
