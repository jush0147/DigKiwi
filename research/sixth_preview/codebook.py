"""Exact global partitions of pieces for each timing of the decision."""
from collections import defaultdict, Counter
from itertools import combinations
from values import union
import json

ALPH="IJLOSTZ"

def glob(mask,u):
    return sum(1<<ALPH.index(p) for i,p in enumerate(u) if mask>>i&1)

def fmt(mask):
    return "".join(p for i,p in enumerate(ALPH) if mask>>i&1)

def maximal(family):
    pool=set(family)-{0}
    return sorted(a for a in pool if not any(a!=b and a&b==a for b in pool))

def partitions(n):
    if not n:
        yield ()
        return
    for parts in partitions(n-1):
        for i in range(len(parts)):
            yield parts[:i]+(parts[i]|1<<(n-1),)+parts[i+1:]
        yield parts+(1<<(n-1),)

ALL=sorted(partitions(7),key=lambda x:(len(x),x))
assert len(ALL)==877

def valid(parts,family):
    total=union(family)
    return all(any(a&b==total&b for a in family) for b in parts)

def analyse(tag,paths,out):
    stats=defaultdict(Counter)
    lines=defaultdict(set)
    live=Counter()
    def check(label,seq,identity):
        f=maximal(seq)
        assert f
        stats[label]["nonempty"]+=1
        if len(f)==1:
            return
        total=union(f)
        need=next(i for i in range(2,len(f)+1)
                  if any(union(group)==total for group in combinations(f,i)))
        stats[label]["need"+str(need)]+=1
        lines[label].add(tuple(f))
        live[label,identity[0],identity[1]]+=1
        print(json.dumps([tag,label,*identity,[fmt(a)for a in f]],separators=(",",":")),file=out)
    num=Counter()
    for path in paths:
        for a,k,u,zs,cost in map(json.loads,open("target/"+path)):
            first=defaultdict(list)
            joint=defaultdict(list)
            num.update(dict(gamespots=1,roots=len(zs),tall=cost["tall"],upper=cost["upper"]))
            for i,z in enumerate(zs):
                last=defaultdict(list)
                for path5,at,entries in z[3]:
                    for xy,m in entries:
                        m=glob(m,u)
                        last[xy].append(m)
                        joint[xy].append(m)
                for xy,masks in sorted(last.items()):
                    first[xy].append(union(masks))
                    check("post",masks,(a,k,xy,i))
            for xy,masks in sorted(first.items()):
                check("pre",masks,(a,k,xy,None))
                check("joint",joint[xy],(a,k,xy,None))
    print(tag,dict(num))
    for name in ["pre","post","joint"]:
        sets=lines[name]
        # Reject every block that cannot be assigned a single common action.
        bad=set(s for s in range(1,128) if any(not valid([s],f) for f in sets))
        minimal=[s for s in sorted(bad) if not any(q!=s and q&s==q for q in bad)]
        allowed=[part for part in ALL if all(b not in bad for b in part)]
        assert allowed==[part for part in ALL if all(valid(part,f) for f in sets)]
        minimum=len(allowed[0])
        designs=["/".join(map(fmt,x)) for x in allowed if len(x)==minimum]
        print(name,dict(stats[name]),"roots with conflict",sum(j==name for j,_,_ in live))
        print("forbid",list(map(fmt,minimal)),"min",minimum,"count",len(designs),designs[:12])

if __name__=="__main__":
    with open("target/conflicts","w") as out:
        analyse("cross",["routes"],out)
        analyse("seven",["u7"],out)
        analyse("old",["r2"],out)
        analyse("combined",["routes","r2"],out)
        analyse("shuffle",["cases"],out)
