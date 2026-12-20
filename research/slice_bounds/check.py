"""Independent lock-by-lock DP and trace checks. Python 3.10+, stdlib only."""
import csv
import gzip
import json
import os
import random
import subprocess
import sys
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from reach import KINDS, rotations

OUT = Path(sys.argv[1]) if len(sys.argv)>1 else Path('data')
BIN = os.getenv('SOLVER', 'target/solver')
TABLE = {}
for line in (OUT/'routes.txt').read_text().splitlines():
    h,p,m,n,*masks = map(int,line.split())
    assert len(masks)==n
    TABLE[h,KINDS[p],m] = masks


def pack(rows):
    return sum(m<<(10*y) for y,m in enumerate(rows))


def unpack(m):
    return tuple(m>>(10*j)&1023 for j in range(3))


def catalogue():
    # Direct translation and rotation. No movement graph.
    results = {}
    for p in KINDS+'O':
        for cells in rotations(p):
            lo = min(y for y,x in cells)
            bottom = [x for y,x in cells if y==lo]
            if len(bottom)!=1:
                continue
            for dx in range(-3,10):
                if all(0<=x+dx<10 for y,x in cells):
                    h = bottom[0]+dx
                    m = sum(1<<((y-lo-1)*10+x+dx) for y,x in cells if y>lo)
                    results.setdefault((h,p),set()).add(m)
    assert {(h,p,m) for (h,p),ts in results.items() for m in ts}==set(TABLE)
    return results


MOVES = catalogue()


@lru_cache(65536)
def payments(s,cash,os,pair):
    # Explicitly enumerate erasure orders and subsets of domino positions
    # on a tuple of rows. Include even the pointless trailing blank rows.
    result = set()
    def erase(rows,old,left,unused):
        result.add((pack(rows[:3]),left,unused))
        for y in range(old):
            rem = left-(10-rows[y].bit_count())
            if rem<0:
                continue
            options = []
            if pair and unused:
                for other in (y-1,y+1):
                    if other>=0:
                        for x in range(9):
                            if not (rows[y]|rows[other])&(3<<x):
                                options.append((other,3<<x))
            for n in range(min(unused,len(options))+1):
                for choice in combinations(options,n):
                    affected = list(rows)
                    for z,b in choice:
                        if affected[y]&b:
                            break
                        affected[y] |= b
                        affected[z] |= b
                    else:
                        del affected[y]
                        erase(affected+[0],old-1,rem,unused-n)
    erase(list(unpack(s))+[0],3,cash,os)
    return result


def direct(src,word,mode):
    # Start with a physically empty hold. No vector times, no dominance,
    # no telescoping fee. Accumulate spare setup units explicitly.
    pair = mode=='pair'
    answer = [400]*len(word)
    cur = {(None,0,0,0,0)}
    for i in range(len(src)-1):
        after = set()
        for held,d,s,cash,os in cur:
            active = src[i+int(held is not None)]
            opts = [(active,held),(held or src[i+1],active)]
            for p,h in opts:
                new_o = int(pair and p=='O')
                after.add((h,d,s,cash+4-2*new_o,os+new_o))
                x = int(word[d])
                if (x,p) not in MOVES:
                    continue
                for z,left,unused in payments(s,cash,os,pair):
                    for m in MOVES[x,p]:
                        if m&z or (mode!='area' and all(z&r for r in TABLE[x,p,m])):
                            continue
                        answer[d] = min(answer[d],i+1)
                        if d+1<len(word):
                            after.add((h,d+1,z|m,left,unused))
        cur = after
    return answer


def solve(lines,mode,prune):
    args = [BIN,OUT/'routes.txt',mode]+([] if prune else ['unpruned'])
    results = subprocess.check_output(args,text=True,input='\n'.join(lines)+'\n')
    return [int(r[2]) for r in csv.reader(results.splitlines())]


def compare():
    rng = random.Random(65209)
    cases = [('OLJSZTI','919'), ('ILJTOSZ','3434'), ('OOOOOOO','01'),
             ('IIIIIIII','1010'), ('OSZIJLT','808')]
    for j in range(120):
        src = ''.join(rng.sample('ISZTLJO',7))+rng.choice('ISZTLJO')
        limit = rng.randint(3,8)
        word = rng.choice('0123456789')
        while len(word)<4:
            word += rng.choice('0123456789'.replace(word[-1],''))
        cases.append((src[:limit],word))
    lines = [f'{j} {s} {w}' for j,(s,w) in enumerate(cases)]
    for mode in ('area','reach','pair'):
        exact = [x for s,w in cases for x in direct(s,w,mode)]
        for prune in (False,True):
            actual = solve(lines,mode,prune)
            assert exact==actual, (mode,prune,next(i for i,x in enumerate(actual) if x!=exact[i]))
        print(mode,len(cases),'explicit Hold tapes,',len(exact),'prefixes matched, both pruning modes')
    assert direct('OLJSZTI','919','pair')==[1,2,5]
    assert direct('OLJSZTI','919','reach')==[1,2,4]


def read(mode):
    with (OUT/(mode+'.csv')).open() as f:
        return {(r['seed'],int(r['d'])):int(r['locks']) for r in csv.DictReader(f)}


def logs():
    bounds = [read(m) for m in ('free','terminal','area','reach','pair')]
    def check(seed,d,i):
        for cost in bounds:
            if (seed,d) in cost:
                assert cost[seed,d]<=i
    for seed,n in [('best100',115),('alternating100',272)]:
        with open('../cheese_extremum/evidence/'+seed+'.jsonl') as f:
            next(f)
            d = 0
            for i,line in enumerate(f,1):
                d += json.loads(line)['dig']
                if d:
                    check(seed,d,i)
            assert d==100 and i==n and bounds[3][seed,d]==n
    seed,src,word = (OUT/'streams.txt').read_text().splitlines()[-1].split()
    assert seed=='neon159_15818451016100473251'
    with open('../cheese_extremum/evidence/flux.csv') as f:
        a = list(csv.DictReader(f))
    assert word==''.join(r['hole'] for r in a)
    for d,row in enumerate(a,1):
        assert d+(int(row['F'])+3)//4==bounds[0][seed,d]
    with gzip.open('../neon_baseline/results/15818451016100473251.jsonl.gz') as f:
        next(f)
        history = [r for r in map(json.loads,f) if "selected" in r]
    assert len(history)==159
    count = 0
    for i,r in enumerate(history):
        assert ''.join(r['q'])==src[r['draws']-5:r['draws']]
        assert r['cur']==src[r['draws']-6]
        g,d = r['g'],100-r['remaining']
        if i+1<len(history) and history[i+1]['remaining']==r['remaining']:
            continue
        h = int(word[d])
        assert r['rows'][g-1]==1023^(1<<h)
        p,y,x,o = r['selected'][:4]
        cells = list(rotations(p))[o%4]
        low = min(a for a,b in cells)
        left = min(b for a,b in cells)
        footprint = {(y+dy-low-g,x+dx-left) for dy,dx in cells}
        assert (-1,h) in footprint, (i,h,p,y,x,o,g,footprint)
        m = sum(1<<(10*a+b) for a,b in footprint if a>=0)
        s = pack(r['rows'][g:g+3])
        assert any(not (s&path) for path in TABLE[h,p,m])
        check(seed,d+1,i+1)
        count += 1
    assert count==100
    print('115, 272 and 159 lock traces, 100 historical dig footprints, 100 hole-only fees matched')


if __name__=='__main__':
    compare()
    logs()
