"""Static dig over-approximation from shape coordinates, independent of move search."""
from functools import cache
from collections import defaultdict
import json

with open('../../support/guideline.json') as f:
    spec=json.load(f)['minos']
forms=defaultdict(set)
for t,c in spec.items():
    squares=c['coords']
    for _ in range(4):
        (y,x),s,*_=sorted(squares)
        if s[0]>y:
            forms[t].add(tuple(sorted((i-y-1,j-x)for i,j in squares if i>y)))
        squares=[(-x,y)for y,x in squares]

@cache
def blocks(b,p):
    out=[]
    for h in range(10):
        for cells in sorted(forms[p]):
            a=list(b)+[0]*3
            for i,j in cells:
                x=j+h
                if not 0<=x<10 or a[i]>>x&1:break
                a[i]|=1<<x
            else:
                while a and a[-1]==0:a.pop()
                out.append((h,tuple(v for v in a if v!=1023)))
    return tuple(out)
