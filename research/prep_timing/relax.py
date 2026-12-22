"""No path search. All grounded placements allowed, in any position, no height cutoff."""
from collections import defaultdict
from functools import lru_cache
from sky import orientations

FULL=1023
def masks(p):
    out=set()
    for v in orientations(p).values():
        bottom=min(i for i,j in v)
        top=max(i for i,j in v)
        out.add(tuple(sum(1<<x for i,x in v if i==y) for y in range(bottom,top+1)))
    return sorted(out)
shapes={p:masks(p) for p in "IJLOSTZ"}

@lru_cache(None)
def edges(b,h,p,dig):
    rows=(FULL^(1<<h),)+b+(0,)*4
    out=set()
    for t in shapes[p]:
        if dig and t[0]!=1<<h:continue
        for y in ([0] if dig else range(1,len(b)+2)):
            if any(r&v for r,v in zip(rows[y:],t)):continue
            if y and not any(r&v for r,v in zip(rows[y-1:],t)):continue
            v=list(rows)
            for i,r in enumerate(t):v[y+i]|=r
            while v[-1]==0:v.pop()
            out.add((tuple(r for r in v[1:] if r!=FULL),v[1:].count(FULL)))
    return out

def pairs(a,b):
    yield b,a
    if a!=b:yield a,b

def solve(before,hs,tape,one_x=None,one_q=None,fixed=None):
    print('pile',before,'holes',hs,'known',tape,'fix',one_x,one_q)
    result={}
    hs=list(map(int,hs))
    h,c=tape[:2]
    after=tape[2:]
    triggered={(c,carry) for p,carry in pairs(h,c)
               for c,num in edges(before,hs[0],p,False) if num==0}
    print('grounded after trigger',len(triggered))
    if fixed is not None:
        assert fixed in triggered
        triggered={fixed}
        print('restrict to',fixed)
    for j in range(-1,5):
        states={(b,h,b,h,(),-1) for b,h in triggered}
        for d in range(4):
            if j==d:
                states=prep(states,hs[d],after[d])
            cur=after[d+(0<=j<=d)]
            states={(b0,h0,c,carry,path+(p,),lines) for b0,h0,b,h,path,lines in states
                    for p,carry in pairs(h,cur) for c,_ in edges(b,hs[d],p,True)}
        live=defaultdict(set)
        for x in range(10):
            if x==hs[-1] or (one_x!=None and x!=one_x):continue
            tail=prep(states,x,after[4]) if j==4 else states
            for b0,h0,b,h,path,lines in tail:
                for q in (one_q or 'IJLOSTZ'):
                    for p,_ in pairs(h,after[4] if j==-1 else q):
                        if edges(b,x,p,True):
                            live[b0,h0,path,lines].add((x,q))
        xx=set().union(*live.values())
        print('slot',j,'classes',len(live),'cells',len(xx),'weight',sum(1 if x in (0,9) else 2 for x,q in xx))
        if live:
            result[j]=xx
            print('  triggers',sorted(set((b,h) for b,h,_,_ in live)))
            print('  types',sorted(set((''.join(path),lines) for _,_,path,lines in live)))
            for q in (one_q or 'IJLOSTZ'):
                print(' ',q,''.join(str(x) for x,r in sorted(xx) if q==r) or '-')
    return result
def prep(states,hole,cur):
    return {(b0,h0,c,carry,path+(p,),lines) for b0,h0,b,h,path,_ in states
            for p,carry in pairs(h,cur) for c,lines in edges(b,hole,p,False)}
if __name__=='__main__':
    a=solve((883,33),'7145','LSIJZTO')
    assert set(a)=={1} and len(a[1])==27
    b=solve((1022,256),'0169','OTIJZSL',5,'T')
    print('geometric possibilities',sorted(b))
    assert sum(1 if x in (0,9) else 2 for x,q in a[1])==50
    c=solve((1022,256),'0169','OTIJZSL',5,'T',((1022,280,24),'T'))
    assert set(c)=={1,3}
