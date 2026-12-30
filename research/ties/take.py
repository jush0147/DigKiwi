"""take.py BLIND OUT STEP     Every STEP-th lock of the 64 published V2 Wide games of #352 (research/visible_cost/blind at f898e2bc): the ordinary rows from the bottom, Hold, the pieces from Current on as they really came,
the next eight holes from the top as they really came, and the locks the player really took for the next 1..8 digs. Offline: pieces and holes that the player could not see yet are in it."""
import sys, gzip, json, glob
B, OUT, STEP = sys.argv[1], sys.argv[2], int(sys.argv[3]); out = []; ends = []
for f in sorted(glob.glob(B + '/*.jsonl.gz')):
    L = [json.loads(l) for l in gzip.open(f, 'rt')]; O = [l['observation'] for l in L if l.get('decision', {}).get('action') == 'play']; s = [O[0]['current']] + O[0]['next']; at = [0]; H = {}
    for a, b in zip(O, O[1:]):
        k = at[-1]; assert b['locked'] == a['locked'] + 1
        k += 2 if a['hold'] is None and b['hold'] is not None else 1   # the first Hold takes one piece more
        see = [b['current']] + b['next']; cur = b['current']
        # Current of the next observation is stream piece k unless it came out of Hold: Hold swaps happen inside a lock, so the next Current is always the next piece of the stream
        assert s[k:k + 6][:len(s) - k] == see[:len(s) - k], (f, b['locked'], s[k:], see); s += see[len(s) - k:]; at.append(k)
    for o in O:
        d, g = 100 - o['remaining'], o['garbage_rows']
        for i in range(g):
            r = 1023 & ~o['rows'][g - 1 - i]; c = r.bit_length() - 1; assert r == 1 << c; assert H.setdefault(d + i, c) == c
    dug = [100 - o['remaining'] for o in O] + [100]; ends.append(len(O))
    for t in range(6, len(O), STEP):
        o = O[t]; d = dug[t]
        if o['hold'] is None or d + 8 > 100 or at[t] + 26 > len(s): continue
        rows = o['rows'][o['garbage_rows']:]
        while rows and not rows[-1]: rows.pop()
        took = [next(u for u in range(t, len(dug)) if dug[u] >= d + k) - t for k in range(1, 9)]
        ends3 = []
        for k in range(1, 6):
            e = t + took[k - 1]; p = O[e] if e < len(O) else None
            r = p['rows'][p['garbage_rows']:] if p else []
            while r and not r[-1]: r.pop()
            ends3 += ['/'.join(map(str, r or [0])), p['hold'] if p else '-']
        out.append(' '.join(['/'.join(map(str, rows or [0])), o['hold'] + ''.join(s[at[t]:at[t] + 26]), ''.join(str(H[d + i]) for i in range(8)), ','.join(map(str, took)), f.split('/')[-1][:2], str(t)] + ends3))
import random; random.Random(1).shuffle(out); open(OUT, 'w').write('\n'.join(out) + '\n'); print(len(ends), 'games, mean locks', sum(ends) / len(ends), ';', len(out), 'boards')
import statistics as S; T = [list(map(int, l.split()[3].split(','))) for l in out]; print('mean preparations really taken for 1..8 digs:', [round(S.mean(t[k] - k - 1 for t in T), 2) for k in range(8)])
