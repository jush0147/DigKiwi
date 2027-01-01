"""The game as far as its last rows need it: landings of a decision, line clears, garbage that comes up. Offline; the players are told only what is public."""
import json, random, subprocess
from pathlib import Path
SHAPES = json.load(open(Path(__file__).parents[2] / 'support/guideline.json'))['minos']; BAG = 'IOTSZJL'
def turn(p, r):
    c, w = [tuple(x) for x in SHAPES[p]['coords']], SHAPES[p]['width']
    for _ in range(r % 4): c = [(w - x - 1, y) for y, x in c]                # (row, column), clockwise
    a, b = min(y for y, _ in c), min(x for _, x in c); return [(y - a, x - b) for y, x in c]
CELLS = {(p, r): turn(p, r) for p in BAG for r in range(4)}
def bag_left(o):
    """What can come after the five pieces in view: seven bags in order, so the pieces seen in the running bag can't."""
    seen = o['locked'] + (o['hold'] is not None) + 6; k = seen % 7; order = [o['current'], *o['next']]; return [p for p in BAG if p not in order[len(order) - min(k, 6):]] if k else list(BAG)
def hole(rng, last):
    while True:
        c = (rng.randrange(18) + 1) // 2
        if c != last: return c
def lock(o, d, piece, hole_of):
    """The observation after decision d, with `piece` as the new last preview; `hole_of(last)` names the hole of a garbage row that comes up. None if the player has no Hold yet."""
    if 'Hold' in d['inputs']: p, hold = o['hold'], o['current']
    else: p, hold = o['current'], o['hold']
    assert p == d['piece']; rows, g, left = o['rows'][:], o['garbage_rows'], o['remaining']
    for y, x in CELLS[p, d['rotation']]:
        y, x = y + d['row'], x + d['column']; assert 0 <= x < 10 and not rows[y] >> x & 1; rows[y] |= 1 << x
    full = [r == 1023 for r in rows]; dug = sum(full[:g]); rows = [r for r in rows if r != 1023]; g, left = g - dug, left - dug
    new = min(9 - g if not any(full) else 1 if dug and g < 3 else 0, left - g)
    for _ in range(new): h = hole_of((1023 ^ rows[0]).bit_length() - 1 if g else None); rows.insert(0, 1023 ^ 1 << h); g += 1
    rows = (rows + [0] * 20)[:20]; return dict(current=o['next'][0], next=o['next'][1:] + [piece], hold=hold, garbage_rows=g, remaining=left, locked=o['locked'] + 1, rows=rows)
class Player:
    def __init__(self, program, *flags): self.at = [program, '--strategy', 'wide_v2', *flags]; self.open = {}
    def ask(self, o, bound):
        """One program for a target; the answer depends on the observation alone."""
        if bound not in self.open:
            for p in self.open.values(): p.stdin.close(); p.wait()
            self.open = {bound: subprocess.Popen([*self.at, '--bound', str(bound)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)}
        p = self.open[bound]; p.stdin.write(json.dumps(o) + '\n'); p.stdin.flush(); d = json.loads(p.stdout.readline()); assert d['action'] in ('play', 'stop'), (d, o); return d
