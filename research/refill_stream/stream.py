"""Exact mask recurrence. A normal vertex sums child demand; a public signal takes its maximum."""
from collections import defaultdict,Counter
import sys,json,lzma
sys.path[:0]=['../hole_queries']
from views import union, maximal, bits, trie
from slots import trim
from cuts import cover,menus
NAMES=('old','flow','erase','reload','both')

def source(name):
    src={'routes':'sixth_preview/evidence/routes','cases':'sixth_preview/evidence/cases',
         'first':'refill_three/evidence/compact','second':'refill_three/evidence/alt-compact'}[name]
    with lzma.open('../'+src+'.xz','rt') as f:yield from map(json.loads,f)

def jobs(rows):
    for a,k,us,roots,cost in rows:
        assert not cost['upper']
        for z,(p,h,b,rs) in enumerate(roots):
            if not rs:continue
            d=[defaultdict(int) for _ in us]
            for r,at,rows in rs:
                seq=tuple((p,*v) for p,v in r[:4+int(at<4)])
                for xy,m in rows:
                    for i in bits(m): d[i][seq,at if at<4 else 4]|=1<<xy
            for u,data in zip(us,d):
                if data:yield (a,k,z,u),data

def mass(a):
    return sum(x.bit_count()for x in a[1:])

def step(children,cap):
    # Join child families, one edge per copy, then pack two per register.
    tab={0:0}
    for group in children:
        nxt=tab.copy()
        for x,n in tab.items():
            for y,k in group.items():
                c=n+k
                if c<=2*cap and c<nxt.get(x|y,c+1):nxt[x|y]=c
        tab=trim(nxt)
    tab.pop(0)
    return trim({m:(n+1)//2 for m,n in tab.items()})

def observe(branches):
    tab={0:0}
    for branch in branches:
        # Each valid branch contributes at least one option at cost one.
        nxt={}
        for x,n in tab.items():
            for y,k in branch.items():
                c=max(n,k)
                if c<nxt.get(x|y,c+1):nxt[x|y]=c
        tab=trim(nxt)
    return tab

def add(tree,prefix):
    for p in prefix:tree=tree.setdefault(p,{})
    return tree

class Tree:
    def __init__(self,d):
        self.reset=set()
        self.head={}
        self.leaves=defaultdict(lambda:defaultdict(lambda:defaultdict(int)))
        for (p,at),m in d.items():
            j=3+int(at<3)
            stem,tail=p[:j],p[j:]
            tip=add(self.head,stem)
            tip[None]=stem
            if 0<at<4 and mass(p[at])-mass(p[at-1])==4:
                self.reset.add(p[:at+1])
            for xy in bits(m):self.leaves[stem][xy//10][tail]|=1<<xy
        self.raw={p:{x:trie(group)for x,group in row.items()} for p,row in self.leaves.items()}
        self.tips={p:union(m for d in row.values() for m in d.values())for p,row in self.leaves.items()}
        self.total=union(self.tips.values())
        self.cache={}
    def post(self,p,x,M,Z,entry):
        key=(p,x,M,Z,entry)
        if key in self.cache:return self.cache[key]
        t=self.raw[p][x]
        def tail(a,v):
            if isinstance(v,int):return {v:1}
            cap=1 if Z and p+(a,) in self.reset else M
            return step([{m:1}for m in maximal(v.values())],cap)
        tab=step([tail(a,v)for a,v in t.items()],entry)
        self.cache[key]=tab
        return tab
    def solve(self,M,mode='flow',initial=1):
        Z=mode in ('reload','both')
        wipe=mode in ('erase','both')
        def visit(node,p):
            cap=initial if not p else 1 if Z and p in self.reset else M
            if None in node:
                assert len(node)==1 and p==node[None]
                if mode=='old':return {self.tips[p]:1}
                return observe(self.post(p,x,M,Z,1 if wipe else cap) for x in self.raw[p])
            return step((visit(v,p+(a,))for a,v in node.items()),cap)
        opts=visit(self.head,())
        return maximal(opts)
    def local(self):
        for p,row in self.raw.items():
            for x,f in row.items():
                y=union(self.leaves[p][x].values())
                # Messages count first actions WITH a downstream binary plan.
                v=len(cover(o for choices in menus(f) for o in choices))
                yield p,x,y,v

def sizes(f):return [m.bit_count()for m in f]
def study(key,d):
    tree=Tree(d)
    loc=Counter()
    for p,x,y,v in tree.local():loc[v]+=1
    cap=8
    base=tree.solve(cap,'old')
    # The strongest restriction can certify the other inclusions at once.
    small=tree.solve(2,'both')
    if small==base:
        return loc,[base]*6
    carry=tree.solve(cap,'flow') if max(loc)>2 else base
    erase=tree.solve(cap,'erase') if max(loc)>2 else base
    reload=tree.solve(cap,'reload') if tree.reset else carry
    both=tree.solve(cap,'both') if tree.reset else erase
    assert tree.solve(2,'flow')==small
    family=[base,carry,erase,reload,both,small]
    for a,b in [(0,1),(1,2),(1,3),(2,4),(3,4),(4,5)]:
        assert all(any(x&z==x for z in family[a])for x in family[b])
    return loc,family

def main(name):
    if name=='routes':
        live={(a,k) for a,k,left,(b,w,h),_ in map(json.loads,lzma.open('../one_pause/evidence/states.xz','rt'))if len(h)==3 and w[0]!='-'}
        assert len(live)==123
        rows=(r for r in source(name)if tuple(r[:2])in live)
    else:rows=source(name)
    hist=Counter()
    diff=Counter()
    totals=Counter()
    with open('target/'+name+'-families','w') as out:
        for j,(key,d)in enumerate(jobs(rows),1):
            loc,groups=study(key,d)
            hist.update(loc)
            for i,f in enumerate(groups):
                totals[i]+=sizes(f)[0]
                if f!=groups[0]:
                    diff[i]+=1
                    if diff[i]<=3:print('diff',i,key,sizes(groups[0])[:4],sizes(f)[:4])
            print(json.dumps([key,sorted(loc.items()),[[hex(x)for x in f]for f in groups]],separators=(',',':')),file=out)
    print(name,j,hist,diff,totals)
if __name__=='__main__':main(sys.argv[1])
