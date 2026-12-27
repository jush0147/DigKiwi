"""Policy frontiers for simultaneous older and newer deadlines across a true refill."""
import json,itertools
from collections import Counter,defaultdict
from functools import lru_cache

P='IJLOSTZ'
@lru_cache(None)
def words(bag,m):
    if m==0:return ('',)
    return tuple(p+t for p in bag for t in words(bag.replace(p,'') or P,m-1))

def keep(points):
    result=[]
    for a,b in sorted(set(points),reverse=True):
        if not result or b>result[-1][1]:result.append((a,b))
    return tuple(result)
def add(u,v):return keep((a+c,b+d) for a,b in u for c,d in v)
def calc(z,rows,j,k):
    assert 0<k<=j<=8 and z['hold']
    m=max(0,j-5)
    universe=words(z['bag'],m)
    N=len(universe)
    trie={}
    clair=defaultdict(set)
    # A: older (first k pieces must dig). B: newer (j digs with at most one non-dig).
    for actions,q,d,p in rows:
        if d==k and p==9:pt=(1,int(k==j))
        elif d==j:pt=(int(p>=k),1)
        else:continue
        dep=max(1,m)
        assert len(actions)==min(d+int(p!=9),dep)
        assert len(q)==max(0,d+int(p!=9)-6)
        for w in universe:
            if not w.startswith(q):continue
            node=trie
            for i,h in enumerate(actions):node=node.setdefault(h,{}).setdefault(w[i:i+1],{})
            node.setdefault('-',set()).add(pt)
            clair[w].add(pt)
    def rec(node,t,won=False):
        # Early stop earning A may precede the last observation. This represents every
        # remaining letter equally (no unobserved draw went into that decision).
        mass=sum(w.startswith(t) for w in universe)
        points=[(int(won)*mass,0)]+[(a*mass,b*mass) for a,b in node.get('-',set())]
        acts={}
        # An A mark at a nonterminal was earned by the actual prefix. All its continuations
        # keep that point, including branches with no subsequent marks.
        won=won or any(a for a,b in node.get('-',set()))
        for h,kids in node.items():
            if h=='-':continue
            absent=sum(w.startswith(t) and w[len(t):len(t)+1] not in kids for w in universe)
            cum=((int(won)*absent,0),)
            for letter,sub in kids.items():
                cum=add(cum,rec(sub,t+letter,won)[0])
            points.extend(cum)
            acts[h]=cum
        return keep(points),acts
    f,arms=rec(trie,'')
    def together(node):
        return max([int((1,1) in node.get('-',set()))]+
                   [sum(together(sub) for sub in kids.values()) for h,kids in node.items() if h!='-'])
    joint=together(trie)
    oracle=((0,0),)
    for w in universe:oracle=add(oracle,keep([(0,0),*clair[w]]))
    both=sum((1,1)in v for v in clair.values())
    return N,f,arms,joint,oracle,both

def run():
    tallies=defaultdict(Counter)
    examples=defaultdict(list)
    with open('target/pairs','w') as out:
        for i,(z,rows) in enumerate(zip(map(json.loads,open('target/roots')),map(json.loads,open('target/paths')),strict=True)):
            for mode in ['old','all9']:
                a=z[mode]
                if len(a)<2 or a[1][0]<1 or a[1][1]!=2:continue
                (j,c),(k,p)=a[:2]
                assert c==1 and p==2
                if mode=='old':assert k<j
                bucket='strict' if mode=='old' else ('equal' if j==k else 'different')
                N,f,arms,both,oracle,omn=calc(z,rows,j,k)
                A=f[0][0];B=f[-1][1]
                status='both' if both else 'split' if A and B else 'older' if A else 'newer' if B else 'none'
                apart=not any(r[0][0]==A and r[-1][1]==B for r in arms.values()) if A and B else False
                counts=tallies[bucket]
                counts[status]+=1
                counts.update(rows=1,frames=N,older_certain=A==N,newer_certain=B==N,joint_certain=both==N,
                              older_possible=A>0,newer_possible=B>0,conflict=len(f)>1,separate_first=apart,
                              clair_diff=f!=oracle,clair_joint_diff=omn!=both,partial_A=0<A<N,partial_B=0<B<N)
                item=i,j,k,N,f,both,omn,apart
                if bucket!='equal' and A and B:examples[bucket,status].append(item)
                print(json.dumps([i,bucket,j,k,N,f,both,arms,oracle,omn],sort_keys=True,separators=(',',':')),file=out)
    for k,c in sorted(tallies.items()):print(k,dict(c))
    for k,c in sorted(examples.items()):
        print(k)
        for row in c:print(*row)
if __name__=='__main__':run()
