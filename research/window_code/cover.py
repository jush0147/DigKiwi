"""Exact minimum first-response sets for finite information sets."""
import json,sys
from itertools import combinations
from collections import Counter,defaultdict
from functools import lru_cache
from evaluate import table,best_by_pair,P

def bits(x):
    while x:
        y=x&-x
        yield y
        x-=y

def subset_min(rows):
    result=[]
    for r in sorted(set(rows),key=lambda x:(x.bit_count(),x)):
        if not any(r&s==s for s in result):
            result.append(r)
    return tuple(result)

@lru_cache(maxsize=100000)
def search(rows):
    if not rows:return 0
    best=None
    for b in bits(rows[0]):
        pick=b|search(tuple(r for r in rows if not r&b))
        if best is None or pick.bit_count()<best.bit_count():
            best=pick
            if pick==b:break
    return best

def collect(a):
    keys=sorted({k for obj in a['data'].values() for k in obj})
    index={s:1<<i for i,s in enumerate(keys)}
    pairs={}
    for q,obj in a['data'].items():
        vals=table(obj)
        for j,best in best_by_pair(vals).items():
            pairs[j,q]=sum(index[k] for k,v in vals.items() if v.get(j)==best)
    return keys,pairs


def cover(a):
    keys,Z=collect(a)
    one=defaultdict(dict)
    two=defaultdict(dict)
    for (j,q),u in Z.items():
        one[j//10,q][j%10]=u
        two[q][j]=u
    for label, groups in [('y',one),('xy',two),('xyq',{None:Z} if Z else {})]:
        for k,rows in groups.items():
            base=subset_min(rows.values())
            ans=search(base)
            assert all(v&ans for v in rows.values())
            yield label,k,rows,keys,ans
