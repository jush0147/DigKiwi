"""Check supported routes with real garbage, kicks and spawn."""
from make import LIFE,TYPES,poses
from proof import landings
import json,sys
from collections import Counter
from functools import cache

src=json.loads((LIFE/'results/source.json').read_bytes())
shapes=dict(poses())
def parse(filename):
    for line in open(filename):
        a=line.split()
        if a[0]=='B':
            start=int(a[1].split('_')[0][1:])
        elif a[0]=='R':
            yield start,tuple(tuple(map(int,a[j:j+4]))for j in range(1,len(a),4))

@cache
def transition(rows,g,rem,move,gravity):
    p,r,x,y=move
    masks=shapes[p,r,x]
    cells=tuple((g+y+i,j)for i,b in enumerate(masks)for j in range(10)if b>>j&1)
    assert len(cells)==4
    if cells[-1][0]>=20:return 'ceiling'
    if cells not in landings(rows,g,TYPES[p],gravity):return 'motion'
    a=list(rows)
    for i,j in cells:
        assert 0<=i<20 and not(a[i]>>j&1)
        a[i]|=1<<j
    dig=a[:g].count(1023)
    assert dig==(y==-1)
    g-=dig
    rem-=dig
    cap=[r for r in a if r!=1023][g:]+[0]*a.count(1023)
    n=min(rem,9 if 1023 not in a else max(3,g)if dig else g)
    if any(cap[20-n:]):return 'refill'
    holes=src['h'][len(src['h'])-rem:][:n]
    result=[1023^(1<<h)for h in reversed(holes)]+cap[:20-n]
    assert len(result)==20
    return tuple(result),n,rem

def replay(start,steps,gravity=True):
    o=src['obs'][start-114]
    rows,g,rem,hold=tuple(o['rows']),o['garbage_rows'],o['remaining'],o['hold']
    for j,v in enumerate(steps):
        cur=src['q'][start-114+j]
        if TYPES[v[0]]!=cur:
            assert hold==TYPES[v[0]]
            hold=cur
        z=transition(rows,g,rem,v,gravity)
        if isinstance(z,str):return start+j+1,z
        rows,g,rem=z
    assert rem==0
    return 0,'ok'

if __name__=='__main__':
    for f in sys.argv[1:]:
        stats=Counter()
        for s,r in parse(f):
            res=replay(s,r)
            if res[0]==0 and not stats[s,res]:
                print(s,r)
            stats[s,res]+=1
        print(stats)
