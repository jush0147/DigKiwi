"""All payoffs are integer numerators. b is identified by its entire support set."""
import json,sys
from collections import defaultdict,Counter
from itertools import zip_longest

def normalized(v):
    by=defaultdict(lambda:defaultdict(set))
    for a,b,j,_,_,q,x,r,_ in v['hits']:
        by[a][b].add((j,x,q,r))
    return {a:[list(map(list,row)) for row in sorted(set(tuple(sorted(t)) for t in mp.values()))] for a,mp in by.items()}

def pay(a,z,masks):
    n=len(a['holes'])
    qs=a['q'] if n>=4 else '-'
    tail={q:'-' if n<5 else ('IJLOSTZ' if len(qs)==1 else qs.replace(q,'')) for q in qs}
    den=(18-(1 if a['holes'][-1] in '09' else 2))*len(qs)*len(tail[qs[0]])
    out={}
    for act,bs in z['table'].items():
        cells=defaultdict(list)
        for b in bs:
            tab=defaultdict(lambda:[0]*(n+2))
            for j,x,q,r in b:
                for k in (qs if q=='-' else q):
                    tab[x,k][j]|=(1<<len(tail[k]))-1 if r=='-' else 1<<tail[k].index(r)
            for cell,row in tab.items():
                cells[cell].append(row)
        def p(m):
            total=0
            js=[i for i in range(n+1) if m>>i&1]
            for (x,k),replies in cells.items():
                top=0
                for row in replies:
                    hit=row[-1]
                    for i in js:hit|=row[i]
                    top=max(top,hit.bit_count())
                total+=(1 if x in (0,9) else 2)*top
            return total
        out[act]=[p(m) for m in masks]
    return den,[max((v[i] for v in out.values()),default=0) for i in range(len(masks))],out

def looper(path,sol):
    for u,v in zip_longest(map(json.loads,open(path)),map(json.loads,open(sol))):
        assert u['id']==v['id']
        yield u,v

def exclude(a,z):
    m=(1<<(len(a['holes'])+1))-1
    den,vals,act=pay(a,z,[m]+[m^(1<<i) for i in range(len(a['holes'])+1)])
    return den,vals,[vals[0]-v for v in vals[1:]]
if __name__=='__main__':
    stats=Counter()
    for a,z in looper(*sys.argv[1:]):
        d,values,delta=exclude(a,z)
        n=sum(i>0 for i in delta)
        stats[n]+=1
        if n>=5:print(a['id'],d,values,delta,flush=True)
    print(stats,file=sys.stderr)
