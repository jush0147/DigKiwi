"""Finite counts. Coordinates are numbers of equally likely four-letter words."""
from dataclasses import dataclass
import sys,json
from pathlib import Path

@dataclass
class Profile:
    a:int
    b:int
    both:int
    nodes:int
    memo:int
    points:list

    @property
    def x(self):return self.points[0][0]
    @property
    def y(self):return self.points[-1][1]
    @property
    def solo(self):return self.a.bit_count()+self.b.bit_count()-self.x-self.y
    @property
    def gap(self):return self.x+self.y-max(x+y for x,y in self.points)
    @property
    def phys(self):return (self.a&self.b&~self.both).bit_count()
    @property
    def info(self):return self.solo+self.gap-self.phys
    @property
    def pure(self):return self.gap>0 and self.solo==self.phys==0
    @property
    def hidden(self):
        return [(x,y) for x,y in self.points if any(
            (y-v)*(p-u)<(q-v)*(x-u) for (u,v) in self.points for (p,q) in self.points if u<x<p)]

def read(file):
    out={}
    for line in file.read_text().splitlines():
        i,t,a,b,c,n,m,*points=line.split()
        item=Profile(*map(int,(a,b,c,n,m)),[tuple(map(int,k.split(','))) for k in points])
        x,y=zip(*item.points)
        assert item.a&item.b&item.both==item.both
        assert item.info>=0 and max(x)<=item.a.bit_count() and max(y)<=item.b.bit_count()
        assert sorted(set(x),reverse=True)==list(x) and sorted(set(y))==list(y)
        out[int(i),int(t)]=item
    return out

def summary(vals):
    return dict(cases=len(vals),both_positive=sum(v.x*v.y>0 for v in vals),
        a_only_gap=sum(v.a.bit_count()>v.x for v in vals),
        b_only_gap=sum(v.b.bit_count()>v.y for v in vals),
        tradeoff=sum(v.gap>0 for v in vals),
        solo=sum(v.solo>0 for v in vals),geometry=sum(v.phys>0 for v in vals),
        information=sum(v.info>0 for v in vals),pure=sum(v.pure for v in vals),
        unsupported=sum(bool(v.hidden) for v in vals),
        points=sum(len(v.points) for v in vals),max_points=max(map(lambda v:len(v.points),vals),default=0),
        total_gap=sum(v.gap for v in vals),total_solo=sum(v.solo for v in vals),
        total_geometry=sum(v.phys for v in vals),total_information=sum(v.info for v in vals))

def analyze(folder):
    inner,outer=[read(folder/(kind+'.txt')) for kind in ['direct','outer']]
    assert len(inner)==450 and inner.keys()==outer.keys()
    same=[]
    conflicts=[]
    compatible=[]
    for k,v in inner.items():
        w=outer[k]
        assert (v.a&~w.a)|(v.b&~w.b)|(v.both&~w.both)==0
        assert all(any(i>=x and j>=y for i,j in w.points) for x,y in v.points)
        if v.points==w.points:same.append(k)
        # A common optimizer must attain both direct individual lower bounds.
        if not any(i>=v.x and j>=v.y for i,j in w.points):conflicts.append(k)
        if (w.x,w.y) in v.points:compatible.append(k)
    assert not set(conflicts)&set(compatible)
    exact=[inner[k] for k in same]
    info=json.loads((folder/'case.json').read_bytes())
    assert info['joint_exact_and_relaxed']['333']==[24,24]
    assert inner[27,73].points==outer[27,73].points==[(24-2*j,20+j) for j in range(5)]
    assert all(a+2*b<=64 for a,b in outer[27,73].points)
    assert inner[5,94].points==outer[5,94].points==[(12,11),(11,12),(10,13),(6,24)]
    out=dict(direct=summary(list(inner.values())),outer=summary(list(outer.values())),
             exact_frontiers=len(same),different_bounds=len(inner)-len(same),
             exact_positive=sum(v.x*v.y>0 for v in exact),
             exact_points=sum(len(v.points) for v in exact),
             exact_tradeoffs=sum(bool(v.gap) for v in exact),
             exact_unsupported=[dict(game=k[0],locked=k[1],pairs=inner[k].hidden)
                                for k in same if inner[k].hidden],
             certified_conflict=len(conflicts),certified_compatible=len(compatible),
             unresolved=len(inner)-len(conflicts)-len(compatible))
    (folder/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print('exact',len(same),'conflict',len(conflicts),'compatible',len(compatible))

if __name__=='__main__':analyze(Path(sys.argv[1]))
