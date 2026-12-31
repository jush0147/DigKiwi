"""Measure how much of the obstacle-free supply test comes from O alone."""
import gzip
import json
from pathlib import Path
import sys
from functools import cache

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'last_chance'))
from make import LIFE, TYPES, source, poses

fit = {piece: set() for piece in TYPES}
for (p, rot, x), m in poses():
    if m[0].bit_count() == 1:
        fit[TYPES[p]].add(m[0].bit_length()-1)
assert [(p, col) for p in TYPES if p != 'O' for col in range(10) if col not in fit[p]] == [('S',0),('Z',9)]
assert not fit['O']


def simple(hold, q):
    return len(q) - max(0, (hold + q).count('O') - 1)


def step(states, cur, holes):
    # For fixed new Hold the furthest dig count dominates every smaller one.
    answer = {}
    for r, d in states.items():
        for p, left in ((cur, r), (r, cur)):
            n = d + int(d < len(holes) and holes[d] in fit[p])
            answer[left] = max(answer.get(left, 0), n)
    return answer


def fixed(start):
    _, hold, _, h, q = source(start)
    @cache
    def exact(t, d, r):
        if d == len(h):
            return True
        if t == len(q):
            return False
        return any(exact(t+1,d,left) or (h[d] in fit[p] and exact(t+1,d+1,left))
                   for p,left in ((q[t],r),(r,q[t])))
    counts = dict(states=0, time_only=0, after_O=0, after_edges=0)
    for t in range(len(q)+1):
        for r in sorted(set(hold+q[:t])):
            for d in range(min(t+1,len(h))):
                counts['states'] += 1
                counts['time_only'] += len(q)-t >= len(h)-d
                counts['after_O'] += simple(r,q[t:]) >= len(h)-d
                ok = exact(t,d,r)
                counts['after_edges'] += ok
                assert ok == (simple(r,q[t:]) >= len(h)-d)
    return counts


def public():
    results = [dict(locks=i+1, lower=0, lost_digs=0, by_game=[0]*64) for i in range(6)]
    examples, skipped, count = {}, 0, 0
    for game in range(64):
        with gzip.open(LIFE.parent/'return_path'/'blind'/f'{game:02}.jsonl.gz') as f:
            for line in f:
                o = json.loads(line).get('observation')
                if not o:
                    continue
                if not o['hold']:
                    skipped += 1
                    continue
                count += 1
                h = [(1023^row).bit_length()-1 for row in reversed(o['rows'][:o['garbage_rows']])]
                q = o['current']+''.join(o['next'])
                assert len(q)==6 and len(h)>0
                states = {o['hold']: 0}
                brute = {(o['hold'],0)}
                for i,cur in enumerate(q):
                    states = step(states,cur,h)
                    # Independent check. Allow wasting a dig and retain every count.
                    brute = {(left,d+hit) for r,d in brute for p,left in ((cur,r),(r,cur))
                             for hit in range(1+int(d<len(h) and h[d] in fit[p]))}
                    assert states == {r:max(d for s,d in brute if r==s) for r in states}
                    assert set(states)=={r for r,d in brute}
                    easy = min(len(h),simple(o['hold'],q[:i+1]))
                    full = max(states.values())
                    assert full <= easy
                    if full < easy:
                        v=results[i]
                        v['lower'] += 1
                        v['lost_digs'] += easy-full
                        v['by_game'][game] += 1
                        examples.setdefault(i+1,dict(game=game,t=o['locked'],hold=o['hold'],queue=q,
                                                       visible=h,without_edges=easy,with_edges=full))
    return dict(positions=count,empty_hold=skipped,horizons=results,first_examples=examples)


if __name__ == '__main__':
    print(json.dumps(dict(fit={p:sorted(v) for p,v in fit.items()},
                          fixed={t:fixed(t) for t in range(129,132)},public=public()), indent=2))
