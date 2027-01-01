"""Check the tied I placements using a separate, motion-free superset."""
from validate import games, holes, TYPES, verify
from witness import placements
import sys
from functools import cache
import json

def check(o):
    # After seeing Z, O is forced. Only the following first bag letter is random.
    assert o['current']=='S' and o['hold']=='I' and ''.join(o['next'])=='TIJLZ'
    q=o['current']+''.join(o['next'])+'O'
    H=holes(o)[:6]
    a=o['rows'][o['garbage_rows']:]
    while a and a[-1]==0:a.pop()
    def children(a,t,d,h):
        for p,left in sorted({(q[t],h),(h,q[t])}):
            for dig in range(int(t-d==2),2):
                for b,action in placements(a,H[d],p,dig):
                    yield b,t+1,d+dig,left,action
    @cache
    def masks(a,t,d,h):
        if d==6:return 127
        if t==7:
            assert d==5
            return sum(1<<i for i,p in enumerate(TYPES) if any(
                next(placements(a,H[d],s,1),None) for s in (p,h)))
        m=0
        for b,k,r,g,_ in children(a,t,d,h):
            m |= masks(b,k,r,g)
        return m
    ans={}
    for b,k,r,g,first in children(tuple(a),0,0,'I'):
        if first not in ((0,1,4,-1),(0,1,5,1)):continue
        m2={}
        for u,t,d,h,action in children(b,k,r,g):
            m=masks(u,t,d,h)
            if m:
                p,rot,x,y=action
                m2[f'{TYPES[p]} {rot} {x} {y}']=''.join(s for j,s in enumerate(TYPES) if m>>j&1)
        ans[str(first[2])]=m2
        masks.cache_clear()
    return ans

def prove(fork):
    o=next(games())[2][139]['observation']
    assert fork['o']==o
    upper=check(o)
    result={}
    first_keys={}
    for first,x,want in [('640','4',5),('674','5',6)]:
        q=o['current']+''.join(o['next'])+'O'
        rows={}
        for k,wins in fork['paths'][first].items():
            prefix={}
            for c,w in wins.items():
                assert w['path'][:2]==[int(first),int(k)] and len(w['path'])<=8
                assert first_keys.setdefault(first,w['keys'][0])==w['keys'][0]
                verify(o,q+c+TYPES.replace(c,''),w['keys'],w['path'],6,prefix)
            s=int(k)
            name=f'{TYPES[s>>12]} {(s>>9)&3} {(s>>5)&15} {(s&31)-1}'
            assert set(wins)<=set(upper[x][name])
            rows[name]=''.join(wins)
        # Upper covers all actions, including those without legal controls.
        for table in [upper[x],rows]:
            assert set(''.join(table.values()))==set('ITSZJL')
            assert max(map(len,table.values()))==want
        result[x]=dict(legal=rows,relaxed=upper[x],best=want)
    return result

if __name__=='__main__':
    print(json.dumps(prove(json.load(open(sys.argv[1]))),indent=2))
