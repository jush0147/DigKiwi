"""after.py STATES.json..   Lines for `fortune`: every board after a lock of a recorded game, and how many garbage rows came in with it."""
import json, sys, os
for f in sys.argv[1:]:
    x = json.load(open(f)); name = os.path.basename(os.path.dirname(f)); S = [s['observable_state'] for s in x]
    for i, (o, n) in enumerate(zip(S, S[1:])):
        dug = o['lines_remaining'] - n['lines_remaining']; rows = [sum(1 << c for c, v in enumerate(r) if v) for r in reversed(n['board'])]
        if n['hold_piece'] is None: continue
        print(name, n['garbage_height'] + dug - o['garbage_height'], json.dumps(dict(current=n['active_piece'], garbage_rows=n['garbage_height'], hold=n['hold_piece'], locked=i + 1, next=n['visible_previews'], remaining=n['lines_remaining'], rows=rows)), sep='\t')
