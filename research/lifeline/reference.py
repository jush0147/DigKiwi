"""Translate simulator cells to the independent column placements."""
from archive import OUT
from verify import sim,ids
from pathlib import Path
import sys,json
TYPES='IOTSZJL'
def poses():
    for p,name in enumerate(TYPES):
        seen=set()
        for r,matrix in enumerate(sim.PIECE_DEFS[ids[name]]['blocks']):
            cells=[(3-i,j)for i,row in enumerate(matrix)for j,x in enumerate(row)if x]
            y=min(i for i,j in cells)
            x=min(j for i,j in cells)
            pattern=tuple(sorted((i-y,j-x)for i,j in cells))
            if pattern in seen:continue
            seen.add(pattern)
            for left in range(10-max(j for i,j in pattern)):
                rows=[sum(1<<(j+left)for i,j in pattern if i==k)for k in range(1+max(i for i,j in pattern))]
                yield (p,r,left),rows
def inputs():
    samples=json.load(open('results/cases.json'))
    src=json.load(open('results/source.json'))
    for e in samples:
        if e['name']=='Wide'and e['t'] not in range(147,151):continue
        if e['name']=='Flux'and e['t']!=150:continue
        o=e['o']
        h=[(1023^a).bit_length()-1 for a in reversed(o['rows'][:o['remaining']])]
        yield e['name']+str(e['t']),o,e['problem']['L'],e['problem']['pool'],h,o['current']+''.join(o['next'])
    for t in range(147,138,-1):
        o=src['obs'][t-114]
        yield 'actual'+str(t),o,159-t,'',src['h'][-o['remaining']:],src['q'][t-114:45]
if __name__=='__main__':
    forms=list(poses())
    assert len(forms)==162
    for key,rows in forms:print(*key,len(rows),*rows)
    for k,o,L,pool,h,q in inputs():
        if len(sys.argv)>1 and k not in sys.argv[1:]:continue
        cap=[x for x in o['rows'][o['garbage_rows']:]if x]
        stock=sum(1<<(2*TYPES.index(p))for p in pool)
        assert len(q)==(6 if pool else L)
        print(k,int(bool(pool)),2_000_000_000,20000,L,len(h),TYPES.index(o['hold']),stock,len(cap),
              *cap,*h,*map(TYPES.index,q))
