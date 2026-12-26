"""Retain the score matrix just before the first post-refill choice."""
from collections import defaultdict
from itertools import zip_longest
import sys, json, lzma, csv
sys.path.insert(0,'../second_hole')
from score import matrices, vmax, domain, read, weight, P, L


def values(a,z):
    m=len(a['holes'])-2
    levels=defaultdict(int)
    if m==1:
        for hs,x,pre,v in matrices(a,z):
            levels[hs,x,pre]=v
    else:
        best={}
        for hs,x,pre,v in matrices(a,z):
            key=hs[:-1],x,pre
            best[key]=vmax(v,best.get(key,0))
        for j in range(m-1,0,-1):
            levels=defaultdict(int)
            for (h,x,t),v in best.items():
                levels[h,x,t[:-1]]+=v
            if j>1:
                best={}
                for (h,x,t),v in levels.items():
                    key=h[:-1],x,t
                    best[key]=vmax(v,best.get(key,0))
    out=defaultdict(dict)
    for ((b,),x,(q,)),v in sorted(levels.items()):
        # Primary target Y. No preference between tied first responses.
        yy=[read(v,y)[1]//L for y in range(10)]
        if any(yy):
            out[P[q]].setdefault(b,[]).append([x,yy])
    return out


def table(obj):
    return {b:{x*10+y:n for x,ys in rows for y,n in enumerate(ys) if n} for b,rows in obj.items()}


def best_by_pair(rows):
    ans=defaultdict(int)
    for scores in rows.values():
        for j,v in scores.items():
            ans[j]=max(ans[j],v)
    return dict(ans)


def solve(a,z):
    assert a['id']==z['id']
    m=len(a['holes'])-2
    last,_,n=domain(a['q'],m)
    N=len(last)*n//len(a['q'])
    data=values(a,z)
    return dict(g=m+2,h=int(a['holes'][-1]),q=a['q'],n=N,data=data)


def check(row,ref):
    y=blind=0
    for obj in row['data'].values():
        v=table(obj)
        y+=sum(weight(j//10)*weight(j%10)*(272//(18-weight(j//10)))*n for j,n in best_by_pair(v).items())
        for x in range(10):
            blind+=weight(x)*(272//(18-weight(x)))*max(sum(weight(k)*s.get(10*x+k,0) for k in range(10)) for s in v.values())
    assert y==int(ref['Y']) and blind==int(ref['blind'])
    assert row['n']*len(row['q'])*272*(18-weight(row['h']))==int(ref['den'])


if __name__=='__main__':
    with open('target/roots') as roots, lzma.open('../second_hole/hits.xz') as hits, open('../second_hole/points.csv') as points:
        for a,z,ref in zip_longest(roots,hits,csv.DictReader(points)):
            obj=solve(json.loads(a),json.loads(z))
            check(obj,ref)
            print(json.dumps(obj,separators=(',',':')))
