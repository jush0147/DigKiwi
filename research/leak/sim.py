"""Boards of published games and the rules of play for them. The player is asked only for what it may see; the true pieces and holes stay here."""
import gzip, json, glob
NAME = 'IOTSZJL'; SHAPES = {}
def tables(name):
    v = iter(map(int, open(name).read().split()))
    for k in NAME:
        n, *ind = [next(v) for _ in range(5)]; f = []
        for _ in range(n):
            x = [next(v) for _ in range(7)]; f.append([x[0] >> 10 * y & 1023 for y in range(4) if x[0] >> 10 * y & 1023])
        for _ in range(12):
            m = next(v); next(v)
            for _ in range(4 * m): next(v)
        SHAPES[k] = [f[i] for i in ind]
class Game:
    """rows above the garbage, visible garbage g, hand, queue from Current on, holes from the top on, digs left, locks so far."""
    def __init__(s, rows, g, hand, queue, holes, left, locked): s.rows, s.g, s.hand, s.q, s.holes, s.left, s.locked, s.at, s.dug = list(rows), g, hand, queue, holes, left, locked, 0, 0
    def see(s):
        top = [1023 ^ 1 << h for h in s.holes[s.dug:s.dug + s.g]][::-1] + s.rows
        return dict(current=s.q[s.at], garbage_rows=s.g, hold=s.hand, locked=s.locked, next=list(s.q[s.at + 1:s.at + 6]), remaining=s.left, rows=top + [0] * (20 - len(top)))
    def play(s, a):
        k = s.q[s.at]
        if a['inputs'][0] == 'Hold': k, s.hand = (s.hand, k) if s.hand else (s.q[s.at + 1], k); s.at += a['inputs'][0] == 'Hold' and a['piece'] != k
        assert k == a['piece'], (k, a)
        f = SHAPES[k][a['rotation']]; y = a['row'] - s.g; dig = y < 0; assert y >= -1
        full = [1023 ^ 1 << s.holes[s.dug]] if dig else []; r = full + s.rows; y += dig
        while len(r) < y + len(f): r.append(0)
        for i, m in enumerate(f): assert not r[y + i] & m << a['column'], a; r[y + i] |= m << a['column']
        n = len(r); r = [x for x in r if x != 1023]; lines = n > len(r)
        if dig: assert lines and n > len(r); s.dug += 1; s.left -= 1; s.g -= 1; s.g = max(s.g, min(3, s.left)) if s.g < 3 else s.g
        elif not lines: s.g = min(9, s.left)
        while r and not r[-1]: r.pop()
        s.rows = r; s.locked += 1; s.at += 1
def games(folder):
    """Every published game as (observations, decisions, pieces from the first Current on, all 100 holes)."""
    for f in sorted(glob.glob(folder + '/*.jsonl.gz')):
        L = [json.loads(l) for l in gzip.open(f, 'rt')]; L = [l for l in L if l.get('decision', {}).get('action') == 'play']; O = [l['observation'] for l in L]; q = [O[0]['current']] + O[0]['next']; at = [0]; H = {}
        for a, b in zip(O, O[1:]):
            k = at[-1] + (2 if a['hold'] is None and b['hold'] is not None else 1); see = [b['current']] + b['next']; assert q[k:] == see[:len(q) - k]; q += see[len(q) - k:]; at.append(k)
        for o in O:
            for i in range(o['garbage_rows']): h = (1023 ^ o['rows'][o['garbage_rows'] - 1 - i]).bit_length() - 1; assert H.setdefault(100 - o['remaining'] + i, h) == h
        yield O, [l['decision'] for l in L], q, at, [H[i] for i in range(100)]
