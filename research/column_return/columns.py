"""Horizontal decompositions before considering rows or movement."""
from collections import defaultdict,Counter
from itertools import product,combinations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def forms(width):
    for p,m in json.loads((ROOT/'support/guideline.json').read_text())['minos'].items():
        a=m['coords']
        seen=set()
        for r in range(4):
            y=min(y for y,x in a)
            x=min(x for y,x in a)
            shape=tuple(sorted((i-y,j-x)for i,j in a))
            if shape not in seen:
                seen.add(shape)
                for left in range(width-max(j for i,j in shape)):
                    rows=[0]*(max(i for i,j in shape)+1)
                    for i,j in shape:rows[i]|=1<<(j+left)
                    yield (p,r,left),rows
            a=[(m['width']-1-j,i)for i,j in a]

def spectrum(width):
    f={k:tuple(sum(v>>x&1 for v in rows)for x in range(width))for k,rows in forms(width)}
    table=defaultdict(list)
    for a,b in product(f,repeat=2):
        values=tuple(x+y for x,y in zip(f[a],f[b]))
        inv=''.join(sorted((a[0],b[0])))
        table[inv,values].append((a,b))
    maxpairs=Counter()
    frequency=Counter()
    firsts=Counter()
    maximum=[]
    largest=max(map(len,table.values()))
    for (p,v),pairs in sorted(table.items()):
        frequency[len(pairs)]+=1
        firsts[len(set(a for a,b in pairs))]+=1
        maxpairs[p]=max(maxpairs[p],len(pairs))
        if len(pairs)==largest:maximum.append([p,v,pairs])
    return dict(poses=len(f),entries=len(table),freq=dict(sorted(frequency.items())),
                firsts=dict(sorted(firsts.items())),maxpairs=maxpairs,maximum=maximum)

if __name__=='__main__':
    tables={n:spectrum(n)for n in (8,10)}
    for d in tables.values():
        assert max(d['freq'])==10 and max(d['firsts'])==8
        assert sum(n*v for n,v in d['freq'].items())==d['poses']**2
    print(json.dumps(tables,separators=(',',':')))
