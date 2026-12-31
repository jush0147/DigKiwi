"""Exhaustive finite check of the last-O split, separate from the stock DP."""
from functools import cache
from itertools import product, permutations
from collections import Counter
import json, csv, sys


def ok(p,h):
    return (p,h) not in (('S','0'),('Z','9'))


def split(u):
    a, b = u.rsplit('O',1)
    return a.replace('O',''), b


def automatic(w):
    return len(w)!=1 and w.count('S')<=1 and w.count('Z')<=1


def explain(row):
    u = row['hold']+row['q']
    assert 'O' in u
    w,b = split(u)
    h = row['visible'][:int(row['O_cap'])]
    assert len(h)==len(w)+len(b)
    if any(not ok(p,c) for p,c in zip(b,h[len(w):])):
        return 'suffix'
    assert not automatic(w)
    if len(w)==1 and not ok(w,h[0]):
        return 'single'
    if w[0]==w[1] and any(not ok(w[0],c) for c in h[:2]):
        return 'equal_first_pair'
    raise AssertionError((u,h))


@cache
def orders(u):
    # Simulate both literal Hold choices. Keep every order ending with O in Hold.
    if len(u)==1:
        return {''} if u=='O' else set()
    out=set()
    for i in (0,1):
        p='' if u[i]=='O' else u[i]
        for s in orders(u[1-i]+u[2:]):
            out.add(p+s)
    return out


@cache
def prefix_orders(w):
    # Alternative description. A source can advance at most one position.
    return {''.join(w[i] for i in perm) for perm in permutations(range(len(w)))
            if all(i<=j+1 for j,i in enumerate(perm))}


@cache
def compatible(word):
    ans=0
    for j,h in enumerate(holes(len(word))):
        if all(ok(p,c) for p,c in zip(word,h)):
            ans |= 1<<j
    return ans


@cache
def holes(n):
    return [''.join(h) for h in product('09*',repeat=n)
            if all(a!=b or a=='*' for a,b in zip(h,h[1:]))]


def check(n):
    words=questions=auto=success=0
    for u in map(''.join,product('IOSZ',repeat=n+1)):
        if 'O' not in u:
            continue
        w,b=split(u)
        assert orders(u)=={a+b for a in prefix_orders(w)}
        words+=1
        questions+=len(holes(len(w)+len(b)))
        possible=0
        for a in orders(u):
            possible |= compatible(a)
        if automatic(w):
            auto+=1
            assert possible==compatible('I'*len(w)+b)
        success+=possible.bit_count()
    return dict(locks=n,words=words,questions=questions,automatic_prefix=auto,can_saturate=success)


if __name__=='__main__':
    rows=list(csv.DictReader(open(sys.argv[1])))
    print(json.dumps(dict(checks=[check(n) for n in range(1,7)],
                          observed=Counter(map(explain,rows)),
                          late=Counter(explain(r) for r in rows if int(r['n5']))),indent=2))
