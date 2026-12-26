"""Explicit piece letters and action tree. No packed arithmetic or prefix masks."""
import sys,lzma,json
from itertools import product
from collections import defaultdict,Counter
from fractions import Fraction as F
from analysis import load,clock

P='IJLOSTZ'
def continuations(qs,m):
    last=defaultdict(list)
    def visit(t,rem):
        if len(t)>m:return
        for p in rem or P:
            last[t].append(p)
            visit(t+p,(rem or P).replace(p,''))
    visit('',qs)
    return last

def undominated(points):
    best={}
    for c,y in points:best[c]=max(y,best.get(c,-1))
    result=[]
    for c,y in sorted(best.items()):
        if not result or result[-1][1]<y:result.append((c,y))
    return result

def combine(left,right):
    if len(right)==1:
        q,r=right[0]
        if not (q or r):return left
        return [(u+q,v+r) for u,v in left]
    return undominated((u+q,v+r) for u,v in left for q,r in right)

def expand(a,z,b,needed):
    m=len(a['holes'])-2
    last=continuations(a['q'],m)
    live=set()
    all_y=defaultdict(lambda:defaultdict(dict))
    for h,rows in z['table']:
        for (x,*tail),val in rows:
            s=''.join(P[p] for p in tail if p!=7)
            if x==10:
                if val&(1 if b==0 else 3):
                    for q in s or a['q']:
                        for j in range(m+1):live.add((q,tuple(h[:j])))
                continue
            for q in s[:1] or a['q']:
                for y in needed.get((x,q),()):
                    levels=[d for d in range(3) if (val>>(10*d+y))&1]
                    if not levels:continue
                    key=(x,y,q)
                    target=all_y[key][tuple(h)]
                    current=[s or q]
                    while len(current[0])<=m:current=[v+p for v in current for p in last[v]]
                    for t in current:target[t]=max(target.get(t,0),1+int(min(levels)<=b))
    return last,live,all_y

def frontier(last,live,paths,q,m):
    tree={}
    for h,tails in paths.items():
        for t,goal in tails.items():
            node=tree
            for j in range(m):node=node.setdefault(h[j],{}).setdefault(t[j+1],{})
            node['goal']=goal
    def rec(h,t,node):
        alive=(q,h) in live
        j=len(h)
        if not node:
            mass=1
            while len(t)<=m:
                mass*=len(last[t])
                t+=last[t][0]
            return [(0 if alive else mass,0)],(0,)*(m+1)
        if j==m:
            goal=node['goal']
            assert goal!=2 or alive
            if goal==2:out=[(0,1)]
            else:out=[(0,0),(1,1)] if alive else [(1,1)]
            return out,tuple(int((q,h[:i]) in live) for i in range(m+1))
        choices=[(0,0)] if alive else []
        wait=(0,)*(m+1)
        for a,kids in node.items():
            points=[(0,0)]
            total=[0]*(m+1)
            for p in last[t]:
                child,w=rec(h+(a,),t+p,kids.get(p,{}))
                points=combine(points,child)
                total=[x+y for x,y in zip(total,w)]
            choices.extend(points)
            wait=tuple(map(max,wait,total))
        return undominated(choices),wait
    return rec((),q,tree)

def run():
    stats=Counter()
    limits=Counter()
    examples={}
    with open('target/frontier','w') as out:
        for (i,a,N,res,data,_),line in zip(load(),lzma.open('evidence/table.xz'),strict=True):
            b=clock(a,'11')
            if b<0:continue
            need=defaultdict(list)
            for x,y,q,*s in data:
                if res[q]<=b:need[x,q].append(y)
            if not need:continue
            m=len(a['holes'])-2
            last,live,all_y=expand(a,json.loads(line),b,need)
            for q,r in res.items():assert ((q,()) in live)==(r<=b)
            for x,y,q,*s in data:
                if res[q]>b:continue
                t=s[b]
                Y=t[0]
                J,L=t[-6:-4]
                f,w=frontier(last,live,all_y[x,y,q],q,m)
                assert list(w)==t[:m+1] and f[0]==(0,J) and f[-1]==(L,Y),(i,x,y,q,t,f,w)
                stats['checked']+=1
                if Y==J:continue
                stats['conflict']+=1
                assert all(yv-J<=cost for cost,yv in f)
                price=max(F(v-J,u) for u,v in f[1:])
                limits[price]+=1
                # Does any intermediate point beat a random choice of the two endpoint policies?
                better=any((v-J)*L>u*(Y-J) for u,v in f[1:-1])
                steep=any(v-r>u-p for (p,r),(u,v) in zip(f,f[1:]))
                stats.update(more_than_two=len(f)>2,strictly_better=better,local_above_one=steep,
                             unit_price=price==1,all_units=L==Y-J,all_collinear=all((v-J)*L==u*(Y-J) for u,v in f))
                for name,val in [('longest',len(f)),('local_above_one',steep),('better',better)]:
                    if val and (name not in examples or val>examples[name][0]):examples[name]=(val,i,x,y,q,N,f)
                print(json.dumps([i,x,y,q,N,f],separators=(',',':')),file=out)
    print('checks',dict(stats))
    print('prices',len(limits),'min',min(limits),'max',max(limits))
    print('most common',limits.most_common(10))
    for name,(v,i,x,y,q,N,f) in examples.items():print(name,v,i,x,y,q,N,f[:5],f[-2:])
if __name__=='__main__':run()
