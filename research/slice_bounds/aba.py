"""Classify all ABA openings at four locks. Produce one replay for every yes."""
import csv
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import permutations
import json
from pathlib import Path
import sys

KINDS = "IJLOSTZ"
# Horizontal residues in the bottom ordinary row: offset of the anchor.
OFFSET = {'L':0,'T':1,'J':2}
# An upright dig for each piece, in the form (rotation,left relative to anchor).
OTHER = {'J':[(1,0)],'L':[(3,-1)],'S':[(1,-1)],'Z':[(1,0)],'T':[(1,0),(3,-1)]}


def strip(p,x):
    l = x-OFFSET[p]
    return (l,7<<l) if 0<=l<=7 else (None,0)


def last(p,a):
    if p=='I':
        return 'I1'+str(a)
    if p in OFFSET and strip(p,a)[1]:
        return p+'2'+str(strip(p,a)[0])
    for angle,dx in OTHER.get(p,[]):
        if 0<=a+dx<=8:
            return p+str(angle)+str(a+dx)


@cache
def openings(bag):
    # From a physically empty hold, keep the four locked piece types.
    def play(current,held,upcoming,history):
        if len(history)==4:
            yield history
            return
        yield from play(upcoming[0],held,upcoming[1:],history+current)
        if held:
            yield from play(upcoming[0],current,upcoming[1:],history+held)
        else:
            yield from play(upcoming[1],current,upcoming[2:],history+upcoming[0])
    return tuple(play(bag[0],None,bag[1:],''))


@cache
def classify(order):
    # Area accepts any setup. Pair excludes O. Real physics requires an I.
    if order[3]=='O':
        return {}
    result = {}
    for j,setup in enumerate(order[:3]):
        p,q = order[:j]+order[j+1:3]
        if p not in OFFSET or q not in OFFSET:
            continue
        for a in range(10):
            u,m = strip(p,a)
            finish = last(order[3],a)
            if not m or not finish:
                continue
            for b in range(10):
                v,n = strip(q,b)
                if not n or m&n:
                    continue
                rest = 1023^(m|n)
                level = 1+int(setup!='O')
                witness = None
                l = (rest&-rest).bit_length()-1
                if setup=='I' and rest==15<<l:
                    level = 3
                    steps = [p+'2'+str(u),q+'2'+str(v),finish]
                    steps.insert(j,'I0'+str(l))
                    witness = ''.join(steps)
                if result.get((a,b),(0,))[0]<level:
                    result[a,b] = level,witness
    return result


def probability(a,b):
    # Unconditioned probability of a,b,a under independent Rounded draws
    # with rejection of the immediately preceding column.
    w = [1]+[2]*8+[1]
    return Fraction(w[a]*w[b]*w[a],18*(18-w[a])*(18-w[b]))


def write(out):
    pairs = [(a,b) for a in range(10) for b in range(10) if a!=b]
    counts = {p:[0]*4 for p in pairs}
    per_bag = Counter()
    with (out/'aba_moves.txt').open('w') as f:
        for bag in map(''.join,permutations(KINDS)):
            if bag[:2] in ('SZ','ZS'):
                continue
            best = {}
            for order in openings(bag):
                for key,value in classify(order).items():
                    if best.get(key,(0,))[0]<value[0]:
                        best[key] = value
            solved = 0
            for a,b in pairs:
                level,moves = best.get((a,b),(0,None))
                counts[a,b][level] += 1
                if level==3:
                    print(bag,f'{a}{b}{a}',moves,file=f)
                    solved += 1
            per_bag[solved] += 1
    assert sum(per_bag.values())==4800
    def total(pair,k):
        return sum(counts[pair][k:])
    with (out/'aba.csv').open('w') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(('holes','area','pair','legal'))
        for a,b in pairs:
            w.writerow([f'{a}{b}{a}']+[total((a,b),k) for k in (1,2,3)])
    mass = sum(probability(*p) for p in pairs)
    data = {'ABA_mass':str(mass),'legal_hole_counts_per_bag':dict(sorted(per_bag.items()))}
    for k,name in enumerate(('area','pair','legal'),1):
        rate = sum(probability(*p)*total(p,k) for p in pairs)/(4800*mass)
        data[name] = {'cases':sum(total(p,k) for p in pairs),
                      'words':sum(total(p,k)>0 for p in pairs),
                      'rounded_given_ABA':str(rate),'decimal':float(rate)}
    with (out/'aba.json').open('w') as f:
        print(json.dumps(data,indent=2),file=f)


if __name__=='__main__':
    write(Path(sys.argv[1]))
