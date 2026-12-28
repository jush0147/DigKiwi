"""Re-enumerate successful interfaces using ordered histories and exact set cover."""
from collections import defaultdict,Counter
from functools import cache
from itertools import combinations
from audit import rows,pack,P,static
from subprocess import run

def read_table(name):
    for line in open('target/'+name):
        b,p,g,*z=map(int,line.split())
        for mask,v in zip(z[::2],z[1::2],strict=True):
            for x in range(10):
                if mask>>x&1:
                    moves[b,P[p],g,x].append(v)
moves=defaultdict(list)
read_table('legal')

def available(h,c):
    for p,t in ((h,c),(c,h)):
        if p!='O':yield p,t

def histories(b,old,w):
    paths=[(b,w[0],())]
    for i,x in enumerate(map(int,old)):
        paths=[(v,t,path+((p,v),)) for u,h,path in paths
               for p,t in available(h,w[i+1]) for v in moves[u,p,9-i,x]]
    return paths

def tail(b,h,w,n):
    # Enumerate exact continuation words. Prefixes not yet constrained by the last old hole.
    front=[(b,h,'',())]
    for i in range(n):
        front=[(v,t,s+str(x),path+((p,v),)) for u,k,s,path in front
               for p,t in available(k,w[4+i]) for x in range(10)
               if not s or int(s[-1])!=x for v in moves[u,p,6-i,x]]
    return front

@cache
def language(b,h,rest):
    words={}
    for v,t,s,path in tail(b,h,'----'+rest,2):
        words.setdefault(s,path)
    return words

def routes(b,old,w):
    return {path:{s:z for s,z in language(v,h,w[4:6]).items() if s[0]!=old[-1]}
            for v,h,path in histories(b,old,w)}

def mincover(universe,sets):
    sets=list({frozenset(z) for z in sets})
    sets=[a for a in sets if not any(a<b for b in sets)]
    for n in range(1,len(sets)+1):
        if any(set().union(*s)==universe for s in combinations(sets,n)):return n
    raise AssertionError

def splits(r):
    widths=[]
    for n in range(4):
        groups=defaultdict(set)
        for z,words in r.items():groups[z[:n]].update(words)
        widths.append(max(map(len,groups.values())))
    return widths

def each():
    for line in open('target/high'):
        b,old,w,n,f=line.split()
        if n=='81':yield int(b),old.zfill(3),w,int(f)

def prepare():
    # Extend only the pair-universal instances. Reuse G=6,5 tables for the first two.
    needs=set()
    for b,old,w,f in each():
        for v,h,path in histories(b,old,w):
            for u,k,s,z in tail(v,h,w,2):
                if s[0]!=old[-1]:
                    for p,t in available(k,w[6]):
                        needs.add((u,P.index(p),4))
    with open('target/q3','w') as out:
        for z in sorted(needs):print(*z,file=out)
    with open('target/q3') as inp,open('target/third','w') as out:
        run(['target/release/refill-cover','legal'],stdin=inp,stdout=out,check=True)
    read_table('third')

def solve():
    for b,old,w,f in each():
        r=routes(b,old,w)
        valid=set().union(*r.values())
        a,u,v,k=splits(r)
        assert a==81 and k==f
        width=mincover(valid,r.values())
        xonly=sum(max(sum(s[0]==str(x) for s in z) for z in r.values()) for x in range(10))
        end={(v,h) for v,h,path in histories(b,old,w)}
        three={s for v,h in end for _,_,s,_ in tail(v,h,w,3) if s[0]!=old[-1]}
        print(b,old,w,k,v,u,width,xonly,len(three),sum(s[0]==s[2] for s in three))

if __name__=='__main__':
    prepare()
    solve()
