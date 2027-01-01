"""play_on.py DECIDE BOUND WORKERS -- FLAGS..   The position of #432 (start 14 after 189 locks), played on by a shipped player through all 210 orders of the next three pieces.
The player gets what it would see in a game: the board, Hold, Current and five pieces. The pieces after the three (which show up later and can't be used within nine locks) are drawn with a fixed seed."""
import sys, json, random, subprocess, itertools
from concurrent.futures import ThreadPoolExecutor
RULES = json.load(open(__file__.rsplit('/', 3)[0] + '/support/guideline.json'))['minos']
def cells(p, r):
    c = [tuple(x) for x in RULES[p]['coords']]; w = RULES[p]['width']
    for _ in range(r % 4): c = [(w - x - 1, y) for y, x in c]                # (row, column); a clockwise turn
    a, b = min(y for y, _ in c), min(x for _, x in c); return [(y - a, x - b) for y, x in c]
ROWS, GARBAGE, START = [959, 991, 959, 895, 1007, 1021, 1021, 65, 1] + [0] * 11, 6, 189
def game(ask, word, bound):
    rest = [p for p in 'IOTSZJL' if p not in word]; rng = random.Random(word); rng.shuffle(rest); more = list('IOTSZJL'); rng.shuffle(more)
    line = list('LITOSZ') + list(word) + rest + more; hold, rows, left, first = 'J', ROWS[:], GARBAGE, None
    for t in range(12):
        d = ask({'current': line[t], 'garbage_rows': left, 'hold': hold, 'locked': START + t, 'next': line[t + 1:t + 6], 'remaining': left, 'rows': rows})
        if d['action'] != 'play': return None, first
        if 'Hold' in d['inputs']: piece, hold = hold, line[t]
        else: piece = line[t]
        assert piece == d['piece'], d
        if t == 0: first = (piece, d['rotation'], d['column'], d['row'])
        for y, x in cells(piece, d['rotation']):
            y, x = y + d['row'], x + d['column']; assert not rows[y] >> x & 1, d; rows[y] |= 1 << x
        left -= sum(r == 1023 for r in rows[:left]); rows = [r for r in rows if r != 1023]; rows += [0] * (20 - len(rows))
        if not left: return START + t + 1, first
    return 999, first
def main():
    at = sys.argv.index('--'); decide, bound, workers = sys.argv[1], sys.argv[2], int(sys.argv[3]); flags = sys.argv[at + 1:]; words = [''.join(w) for w in itertools.permutations('IOTSZJL', 3)]
    def part(k):
        p = subprocess.Popen([decide, *flags, *(['--bound', bound] if bound != '0' else [])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        def ask(o): p.stdin.write(json.dumps(o) + '\n'); p.stdin.flush(); return json.loads(p.stdout.readline())
        out = [(w, *game(ask, w, int(bound))) for w in words[k::workers]]; p.stdin.close(); p.wait(); return out
    with ThreadPoolExecutor(workers) as e: out = [x for y in e.map(part, range(workers)) for x in y]
    done = [n for _, n, _ in out]; n = lambda k: sum(x is not None and x <= k for x in done)
    print(f"bound {bound} | {' '.join(flags)}\n  first lock {sorted({str(f) for _, _, f in out})}  within 197: {n(197)}  within 198: {n(198)}  within 199: {n(199)}  within 200: {n(200)}  given up: {done.count(None)}  of {len(done)}", flush=True)
main()
