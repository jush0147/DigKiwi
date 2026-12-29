"""Check exploratory witnesses and deadlines with separate cell geometry."""
from collections import Counter
from functools import lru_cache
import json,sys
from pathlib import Path
from measure import HERE,s,load,left,arrival
from second import Replay

P='IOTSZJL'
rules=json.loads((HERE.parents[1]/'support/guideline.json').read_text())
forms={}
for p in P:
    m=rules['minos'][p]
    a=m['coords']
    forms[p]={}
    seen=set()
    for r in range(4):
        x=min(x for y,x in a)
        y=min(y for y,x in a)
        shape=tuple(sorted((v-y,u-x)for v,u in a))
        if shape not in seen:
            seen.add(shape)
            for col in range(10-max(u for v,u in shape)):
                forms[p][r,col]=tuple((v,u+col)for v,u in shape)
        a=[(m['width']-1-u,v)for v,u in a]

def position(o):return tuple(u for u in o['rows'][o['garbage_rows']:] if u)

def lock(rows,h,shape,y):
    a=[1023^(1<<h),*rows,0,0,0,0]
    landing=[(v+y+1,u) for v,u in shape]
    if any(a[v]>>u&1 for v,u in landing):return
    if all(v>0 and not a[v-1]>>u&1 for v,u in landing):return
    for v,u in landing:a[v]|=1<<u
    dug=int(a[0]==1023)
    assert dug==int(y<0)
    return tuple(m for m in a[1:] if m and m!=1023),dug

def verify(case,arm,trace):
    o=case['o']
    src=o['current']+''.join(o['next'])
    holes=case['holes']
    d=len(holes)
    k=case[arm]
    price=case['prices'][int(arm=='sub')]
    first=list(map(int,price[0].split('/')))
    t=case['t']
    assert o==trace[t][0]
    a,r,x,y=first
    p=P[a]
    hold=o['hold'] if p==src[0] else src[0]
    cap,dug=lock(position(o),holes[0],forms[p][r,x],y)
    nxt=trace[t+1][0]
    assert (cap,hold,dug)==(position(nxt),nxt['hold'],o['remaining']-nxt['remaining'])
    if 'route' in k:
        board=position(o)
        reserve=o['hold']
        j=0
        replay=Replay(o)
        assert k['route'][0]==first
        for n,((a,r,x,y),keys)in enumerate(zip(k['route'],k['inputs'],strict=True)):
            p=P[a]
            shape=forms[p][r,x]
            pts=[[v+y+replay.g,u]for v,u in shape]
            board,hit=lock(board,holes[j],shape,y)
            reserve=replay.play(src[n],reserve,dict(piece=p,keys=keys,cells=pts,digs=hit,cap=list(board)))
            j+=hit
        assert j==d and len(k['route'])<=case['limit']
    # Stronger optimistic test. No spawn, entry, ceiling, refill or key restrictions.
    limit=next((e['l']-1 for e in k['tests'] if e['possible']),case['limit'])
    @lru_cache(None)
    def possible(n,j,reserve,rows):
        if n+d-j>limit:return False
        if j==d:return True
        for p,h in [(src[n],reserve),(reserve,src[n])]:
            for shape in forms[p].values():
                for y in range(-1,len(rows)+1 if n+d-j<limit else 0):
                    z=lock(rows,holes[j],shape,y)
                    if z and possible(n+1,j+z[1],h,z[0]):return True
        return False
    assert not possible(1,dug,hold,cap),(case['i'],arm,limit)
    return limit+1,len(k.get('route',[])) or 100

def main(path):
    cases=json.loads(path.read_bytes())
    assert len(cases)==len({c['i']for c in cases})==55
    out={}
    for case in cases:
        seed,a,b,log,_,f=load(s,case['i'])
        v=f['v']
        assert seed==case['seed'] and f['t']==case['t']
        assert case['prices']==[v['costs'][i] for i in [v['indices'][0],v['best']]]
        t=case['t']
        o=case['o']
        g=o['garbage_rows']
        d=f['count']
        assert case['holes']==[(1023^r).bit_length()-1 for r in reversed(o['rows'][g-d:g])]
        assert case['limit']==min(d+2,6)
        lo,hi=verify(case,'wide',a['trace'])
        u,w=verify(case,'sub',b['trace'])
        label='wide' if hi<u else 'sub' if w<lo else 'equal' if lo==hi==u==w else 'unresolved'
        assert label==case['verdict']
        group=out.setdefault(label,Counter())
        start=log[0]['t']
        target=left(a,t)-d
        times=[arrival(q,target)-t for q in [a,b]]
        assert times[0]>=lo and times[1]>=u
        group.update(n=1,locks_saved=times[0]-times[1],d24=left(a,start+24)-left(b,start+24),
                     finish_saved=a['pieces']-b['pieces'],wide_witness=int(hi<100),sub_witness=int(w<100),
                     sub_matched_or_beat_witness=int(times[1]<=w<100),
                     local_wins=int(times[0]>times[1]),local_losses=int(times[0]<times[1]),
                     finish_wins=int(a['pieces']>b['pieces']),finish_losses=int(a['pieces']<b['pieces']))
    print(json.dumps(out,indent=2))

if __name__=='__main__':main(Path(sys.argv[1]))
