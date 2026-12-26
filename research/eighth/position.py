"""Public summaries of the dig-seven endpoints, without hidden suffixes."""
from dataclasses import dataclass
from input_data import *
from collections import Counter
@dataclass(frozen=True,order=True)
class End:
    t:int
    held:str
    g:int
    rows:tuple
    level:int
    path:tuple
    parents:tuple

    def query(self,level,h,supply):
        return (level,h,self.held,supply,self.g,len(self.rows),*self.rows)

    def burden(self,h):
        # Number of buried cells, then ordinary area and surface.
        roof=hidden=area=block=0
        heights=[0]*10
        for y in reversed(range(len(self.rows))):
            r=self.rows[y]
            block+=r>>h&1
            area+=r.bit_count()
            for j in range(10):
                if r>>j&1:heights[j]=max(heights[j],y+1)
            roof|=r
            hidden+=(roof^r).bit_count()
        return hidden,area,block,sum(abs(x-y) for x,y in zip(heights,heights[1:])),self.t

def parse(lines):
    data=[]
    for l in lines:
        if l.startswith('@'):
            _,i,h,states,n,m,ns=map(int,l.replace('@','0').split())
            assert len(data)==i
            ends=[]
            data.append((dict(h=h,states=states,paths=n,distinct=m,ns=ns),ends))
            continue
        left,right,parents=l.split('|')
        level,t,p,g,*path=left.split()
        a=[]
        for x in right.split():
            j,r=map(int,x.split(','))
            a.extend([0]*(j-len(a)))
            assert j==len(a)
            a.append(r)
        ends.append(End(int(t),p,int(g),tuple(a),int(level),tuple(path),tuple(parents.split())))
    for info,ends in data:
        assert len(ends)==info['distinct'] and len(set(ends))==len(ends)
        assert all(e.t-3==len(e.path) for e in ends)
    return data

def reach(build,queries,forward=False):
    if not queries:return []
    s=subprocess.check_output([build/'reach']+(['forward'] if forward else []),
                              input=encode([*rules(),*queries]),text=True)
    out=[]
    for line in s.splitlines():
        ok,n,*steps=line.split()
        assert int(ok)==int(bool(steps))
        out.append(steps)
    assert len(out)==len(queries)
    return out
