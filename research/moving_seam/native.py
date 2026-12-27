"""Independently rebuild successful topology on three cases with known local draws."""
from roots_mid import read
from functools import lru_cache
import json,sys,subprocess
sys.path.insert(0,'../double_return')
from ceiling import trim,move,choose,count


def compare(x,t):
    assert len(x['words'])==1
    source=x['tape']+x['words'][0]
    holes=list(map(int,x['holes']))
    g=x['g']
    start=(0,0,trim(x['b']),x['hold'],g)
    requests=set()
    allowed=None

    @lru_cache(None)
    def successors(s,h):
        n,d,b,hold,G=s
        options=set()
        for piece,keep in choose(source[n],hold):
            key=b,tuple((h+i)%10 for i in range(G)),piece
            for dig in ([True] if n-d==2 else [False,True]):
                for v in move(b,h,piece,dig):
                    a=G
                    if dig:a=max(3,G-1)
                    elif count(v)==count(b)+4:a=9
                    options.add(((n+1,d+dig,v,keep,a),key))
        return sorted(options)

    @lru_cache(None)
    def solve(s,h):
        n,d,b,hold,G=s
        win=0
        edges=set()
        for j,k in successors(s,h):
            if allowed is not None and (j[1]-d,j[2]) not in allowed.get(k,()):continue
            if j[1]==g+1:
                m=1<<h
            elif j[1]==g and d<g:
                m=sum(solve(j,c)[0] for c in range(10) if c!=h)
            else:
                m=solve(j,h if d==g else holes[j[1]])[0]
            if m:
                requests.add(k)
                win|=m
                edges.add(j)
        return win,edges

    outer=solve(start,holes[0])[0]
    size=solve.cache_info().currsize
    solve.cache_clear()
    successors.cache_clear()
    query=sorted(requests)
    native=subprocess.check_output(['target/release/confirm'],text=True,
            input=''.join(json.dumps(k)+'\n' for k in query))
    allowed={k:{(d,tuple(v)) for d,v in values}
             for k,values in zip(query,map(json.loads,native.splitlines()),strict=True)}
    # Follow only edges extendible to success. At d=g compare winning holes.
    found={}
    def visit(s):
        if s in found:return
        d=s[1]
        if d==g:
            m=sum(solve(s,c)[0] for c in range(10) if c!=holes[-1])
            found[s]=m,set()
            return
        m,edges=solve(s,holes[d])
        if m:found[s]=m,edges
        for v in edges:visit(v)
    visit(start)
    states=[(n,d,trim(b),H,G) for (n,d,b,H,G),_,_ in t[2]]
    ref={}
    for i in reversed(range(len(states))):
        _,links,tail=t[2][i]
        m=sum(1<<h for h,_ in tail)
        for j,guard,_ in links:
            assert guard==1
            m|=ref[states[j]][0]
        ref[states[i]]=m,{states[j] for j,_,_ in links}
    assert ref==found
    nlinks=sum(len(v) for _,v in ref.values())
    solve.cache_clear()
    successors.cache_clear()
    move.cache_clear()
    return [size,len(query),len(ref),nlinks,outer,ref.get(start,(0,))[0]]


if __name__=='__main__':
    for i,(x,t) in enumerate(zip(read('input'),read('input.graph'),strict=True)):
        if i in (49,139,592,71,494,298):
            print(i,compare(x,t),flush=True)
