"""Retrospective localization of seals. This module is never called by play."""
from functools import cache
from collections import Counter
from pathlib import Path
import sys,csv,gzip,json
from zipfile import ZipFile
from reference import FORMS
from draw import name

def cap(o):
    c=o['rows'][o['garbage_rows']:]
    while c and not c[-1]:c.pop()
    return tuple(c)

def frontier(turns,t,direct):
    obs=[r['observation'] for r in turns[t:t+9]]
    holes=obs[0]['rows'][:obs[0]['garbage_rows']][::-1]
    assert len(holes)>=7
    q=[o['current'] for o in obs[:8]]
    assert q[:6]==[obs[0]['current'],*obs[0]['next']]
    def placements(c,d,p,strict):
        h=holes[d]
        board=(h,)+c+(0,0,0,0)
        for x,rows,bottom in FORMS[p]:
            if strict and (bottom.count(0)!=1 or h>>(x+bottom.index(0))&1):continue
            def ok(i):
                return all(not (board[i+j]&v) for j,v in enumerate(rows))
            for i in range(len(c)+1,-1,-1):
                if not ok(i) or (i and ok(i-1)): continue
                if not strict or not i:
                    b=list(board)
                    for j,m in enumerate(rows): b[i+j]|=m
                    bb=[r for r in b[1:] if r!=1023]
                    while bb and not bb[-1]:bb.pop()
                    if not direct or i-1+len(rows)<=6:
                        yield tuple(bb),d+(i==0)
                if direct:break
    @cache
    def possible(j,c,d,h):
        if d==6: return not c or not c[0]&(1023^holes[6])
        if j==8:return False
        for played,held in sorted({(q[j],h),(h,q[j])}):
            for after,nd in placements(c,d,played,j-d==2):
                if possible(j+1,after,nd,held):return True
        return False
    last=next(j for j,o in enumerate(obs) if obs[0]['remaining']-o['remaining']==6)
    # Losing feasibility is monotone on a path of allowed moves. Query both
    # an inner and an outer move set from each actually reached prefix.
    first=None
    for j,o in enumerate(obs[:last+1]):
        d=obs[0]['remaining']-o['remaining']
        assert j-d<=2
        if not possible(j,cap(o),d,o['hold']):
            if first is None:first=j
        else:assert first is None
    possible.cache_clear()
    assert first is not None
    return first

def main(folder):
    with (folder/'interventions.csv').open() as f: rows=list(csv.DictReader(f))
    stats=[]
    with ZipFile(folder/'games.zip') as z:
        for r in rows:
            if int(r['prior_g'])<7 or r['b_sealed']!='1' or r['b_hit8']!='1':continue
            i,t=int(r['i']),int(r['t'])
            turns=[json.loads(x) for x in gzip.decompress(z.read(name(i,'branch'))).splitlines()[:-1]]
            inner=frontier(turns,t,True)
            outer=frontier(turns,t,False)
            assert inner<=outer
            stats.append(dict(i=i,t=t,direct=inner,relaxed=outer))
            print(i,t,inner,outer,flush=True)
    with (folder/'exits.csv').open('w') as f:
        w=csv.DictWriter(f,list(stats[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(stats)
    print(Counter((r['direct'],r['relaxed']) for r in stats))

if __name__=='__main__':main(Path(sys.argv[1]))
