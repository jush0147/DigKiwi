"""Reduce labeled #215 success marks to unordered chance subtrees and extract the labeled first cut."""
import json,lzma
from functools import lru_cache
from collections import defaultdict,Counter
from data import records,expand
from analysis import clock

@lru_cache(None)
def T(tree):
    dead,safe=tree
    if isinstance(safe,int):return (dead,safe) if safe>=0 else (dead,)+(0,)*(1-safe)
    if not safe:raise ValueError('nonterminal node has no represented levels')
    out=[dead]+[0]*len(T(safe[0][0]))
    for action in safe:
        values=tuple(map(sum,zip(*(T(child) for child in action))))
        out=list(map(max,out,(values[0],)+values))
    return tuple(out)

def build(paths,q,m,last,live,index=None):
    raw_arms={}
    raw={}
    for h,words in paths.items():
        for word,goal in words.items():
            node=raw
            for j in range(m):
                node=node.setdefault(h[j],{}).setdefault(word[j+1],{})
            node['score']=goal
    def visit(h,t,node):
        k=len(h)
        if k==m:return (1,int(node['score']==2))
        arms=set()
        dead=0
        for a,entries in node.items():
            children={p:visit(h+(a,),t+p,kids) for p,kids in entries.items()}
            # All missing next letters have zero Y. They can keep C if and only if h+a can.
            if (q,h+(a,)) in live:
                arm=tuple(sorted(children.values(),key=repr))
                arms.add(arm)
                if not k:
                    labeled[a]={p:T(child) for p,child in sorted(children.items())}
                    raw_arms[a]=arm
            else:
                score=sum(value(c) for c in children.values())
                dead=max(dead,score)
                if not k:labeled[a]=score
        # Keep depth explicit in empty nodes via null levels.
        return (dead,tuple(sorted(arms,key=repr))) if arms else (dead,-(m-k))
    labeled={}
    tree=visit((),q,raw)
    if index is not None:
        dead,arms=tree
        for a,score in sorted(labeled.items()):
            if not isinstance(score,int):index[a]=arms.index(raw_arms[a])
            elif score==dead:index[a]=-1
        # Any single zero-Y safe option suffices if no positive safe action exists.
        if not raw_arms:index[min(h[0] for p,h in live if p==q and len(h)==1)]=-2
    return tree,dict(sorted(labeled.items()))

@lru_cache(None)
def value(tree):
    dead,safe=tree
    if isinstance(safe,int):return dead
    return max(dead,max(sum(map(value,a)) for a in safe))

def run():
    targets=defaultdict(dict)
    for (i,x,y,q),B,t,f in records():targets[i][x,y,q]=(B,t)
    counts=Counter()
    with open('target/actions','w') as actions,open('target/trees','w') as out,open('target/labels','w') as labels:
        for i,(root,line) in enumerate(zip(open('target/roots'),lzma.open('../old_deadline/evidence/table.xz'),strict=True)):
            if i not in targets:continue
            need=defaultdict(list)
            for x,y,q in targets[i]:need[x,q].append(y)
            a=json.loads(root)
            m=len(a['holes'])-2
            b=clock(a,'11')
            last,live,all_y=expand(a,json.loads(line),b,need)
            for (x,y,q),(B,t) in targets[i].items():
                index={}
                tree,label=build(all_y[x,y,q],q,m,last,live,index)
                print(json.dumps([[i,x,y,q],index],separators=(',',':')),file=actions)
                assert (q,()) in live and T(tree)==t
                counts.update(roots=1,live_actions=sum(not isinstance(entry,int) for entry in label.values()),
                              all_actions=len(label))
                print(json.dumps([[i,x,y,q],B,tree],separators=(',',':')),file=out)
                print(json.dumps([[i,x,y,q],label],separators=(',',':')),file=labels)
            value.cache_clear()
            T.cache_clear()
    print(dict(counts))

if __name__=='__main__':run()
