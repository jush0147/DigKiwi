"""Only the fixed eleven-lock clock of #215. All comparisons condition on already visible x,y,q."""
import sys,json,lzma
sys.path.insert(0,'../old_deadline')
from analysis import clock
from front import expand,continuations

def sizes(last,q,N,m):
    B=[N]
    for i in range(m):
        assert B[-1]%len(last[q])==0
        B.append(B[-1]//len(last[q]))
        q+=last[q][0]
    assert B[-1]==1
    return tuple(B)

def records():
    old=iter(map(json.loads,lzma.open('../old_deadline/evidence/frontier.xz')))
    source=lzma.open('../old_deadline/evidence/counts.xz')
    for i,(a,(idx,res,data)) in enumerate(zip(map(json.loads,open("target/roots")),map(json.loads,source),strict=True)):
        assert i==idx
        b=clock(a,'11')
        if b<0:continue
        m=len(a['holes'])-2
        last=continuations(a['q'],m)
        N=sum(len(v) for u,v in last.items() if len(u)==m)//len(a['q'])
        for x,y,q,*r in data:
            if res[q]>b:continue
            row=r[b]
            if row[0]==row[-6]:continue
            u,v,w,p,n,points=next(old)
            assert (i,x,y,q,N)==(u,v,w,p,n)
            yield (i,x,y,q),sizes(last,q,N,m),tuple(row[:m+2]),tuple(map(tuple,points))
    assert next(old,None) is None
