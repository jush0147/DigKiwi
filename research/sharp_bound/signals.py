"""Exact first-response information experiments on the two certified route sets."""
from collections import defaultdict
from itertools import permutations
import json
from pathlib import Path


def frontier(worlds, good, signal):
    groups = defaultdict(set)
    for w in worlds:
        groups[signal(w)].add(w)
    # Each cell has an immediate-dig option and a preparation option.
    opt = {(0,0)}
    for cell in groups.values():
        k = len(cell & good)
        choices = {(u+a,v+b) for u,v in opt for a,b in [(len(cell),0),(k,k)]}
        opt = set()
        best = -1
        for u,v in sorted(choices,reverse=True):
            if v>best:
                best = v
                opt.add((u,v))
    return sorted(opt,reverse=True)


records = [json.loads(l) for l in Path('target/routes').read_text().splitlines()]
for g,idx,bad in [(4,116178,'O'),(5,81024,'OS')]:
    worlds = {''.join(w) for w in permutations('IJLOSTZ',g-2)}
    good = {w for w in worlds if not w.startswith(bad)}
    for key,expected in [('D',worlds),('P',good)]:
        assert {w[1:] for i,k,_,_,w,_ in records if i==idx and k==key} == expected
    print('g',g,'failed after P',sorted(worlds-good))
    for n in (5,6,7):
        print('Next',n,frontier(worlds,good,lambda w:w[:n-5]))
    print('binary',frontier(worlds,good,lambda w:w.startswith(bad)))
