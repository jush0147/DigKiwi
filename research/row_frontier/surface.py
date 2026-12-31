"""How far does an O-only upper bound survive actual occupancy constraints?"""
from stock import LIFE, TYPES, poses, simple, step
import csv
import sys
import gzip
import json

shapes = {p: [] for p in TYPES}
for (i, r, x), masks in poses():
    shapes[TYPES[i]].append((tuple(masks),(i,r,x)))


def placements(a, h, p, dig):
    # Omit motion, ceiling and refill. The garbage surface stays at -1.
    for m, action in shapes[p]:
        if dig and m[0] != 1<<h:
            continue
        for y in ([-1] if dig else range(len(a)+1)):
            cells = m[1:] if dig else (0,)*y + m
            if any(u&v for u,v in zip(a,cells)):
                continue
            if not dig and not any(u&v for u,v in zip((1023^(1<<h),)+a,cells)):
                continue
            b = list(a) + [0]*max(0,len(cells)-len(a))
            for i, bits in enumerate(cells):
                b[i] |= bits
            yield tuple(v for v in b if v != 1023), action+(y,)


def counts(o, h, q, target):
    a = o['rows'][len(h):]
    while a and not a[-1]:
        a.pop()
    states = {(tuple(a),0,o['hold'])}
    for i,cur in enumerate(q):
        children = set()
        for a,d,r in states:
            for p,left in {(cur,r),(r,cur)}:
                for dig in (0,1):
                    if d+dig+simple(left,q[i+1:]) < target:
                        continue
                    for b, _ in placements(a,h[d],p,dig):
                        children.add((b,d+dig,left))
        states = children
        yield len(states)
    assert not states


def main():
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('game t hold q visible O_cap edge_cap n1 n2 n3 n4 n5 n6'.split())
    for game in range(64):
        with gzip.open(LIFE.parent/'return_path'/'blind'/f'{game:02}.jsonl.gz') as f:
            for line in f:
                o = json.loads(line).get('observation')
                if not o or not o['hold']:
                    continue
                h = [(1023^row).bit_length()-1 for row in reversed(o['rows'][:o['garbage_rows']])]
                q = o['current']+''.join(o['next'])
                states = {o['hold']: 0}
                for cur in q:
                    states = step(states,cur,h)
                easy = min(len(h),simple(o['hold'],q))
                exact = max(states.values())
                if exact < easy:
                    assert easy in (5,6)
                    out.writerow([game,o['locked'],o['hold'],q,''.join(map(str,h)),easy,exact,*counts(o,h,q,easy)])


if __name__ == '__main__':
    main()
