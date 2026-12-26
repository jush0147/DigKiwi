"""Unpacked Y-only reference. Use explicit draws and independent scalar max per column."""
import lzma
import json
from collections import defaultdict
from functools import lru_cache
from itertools import zip_longest

P='IJLOSTZ'


@lru_cache(None)
def expand(q,m):
    out=defaultdict(list)
    def visit(word,avail):
        if len(word)==m+1:
            for n in range(len(word)+1):
                out[word[:n]+(7,)*(4-n)].append(word)
            return
        for p in avail or P:
            visit(word+(P.index(p),),(avail or P).replace(p,''))
    visit((),q)
    return out


def reference(a,z):
    m=len(a['holes'])-2
    words=expand(a['q'],m)
    value={}
    for heads,rows in z['table']:
        possible=defaultdict(int)
        for (x,*prefix),mask in rows:
            if mask&1023:
                for w in words[tuple(prefix)]:
                    possible[x,w]|=mask&1023
        for (x,w),mask in possible.items():
            key=tuple(heads),x,w
            for y in range(10):
                if mask>>y&1:
                    value[key,y]=1
    # Sum over observations. Only then choose the latest still-free action.
    for k in range(m,0,-1):
        total=defaultdict(int)
        for ((h,x,w),y),n in value.items():
            total[(h,x,w[:-1]),y]+=n
        if k==1:
            return {(h[0],x,y,P[w[0]]):n for ((h,x,w),y),n in total.items()}
        value=defaultdict(int)
        for ((h,x,w),y),n in total.items():
            key=(h[:-1],x,w),y
            value[key]=max(value[key],n)


if __name__=='__main__':
    count=0
    with open('target/roots') as src, lzma.open('../second_hole/hits.xz') as hits,open('target/rows') as ref:
        for i,(line,raw,expected) in enumerate(zip_longest(src,hits,ref)):
            a,z,r=map(json.loads,(line,raw,expected))
            v=reference(a,z)
            assert v=={(b,x,y,q):n for q,d in r['data'].items() for b,rows in d.items()
                       for x,vals in rows for y,n in enumerate(vals) if n},i
            count+=len(v)
    print('all',i+1,'roots agree, positive b,x,y,q values',count)
