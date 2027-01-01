"""Rediscover candidate questions by matching old triples to distinct response profiles."""
from collections import defaultdict
from itertools import combinations,product
from worlds import BAGS, GOALS, cases,save
from geo import blocks

def pool(tag,u):
    # Enumerate freely translated dig shapes, generating the holes from the placements.
    bag=BAGS[tag]
    size=len(cases(tag)[0][2])+3
    queue=(bag[2:]+u)[:size]
    opts=defaultdict(set)
    def extend(b,h,w,first):
        if len(w)==size:
            opts[w].add(first)
            return
        c=queue[len(w)]
        for p in sorted({h,c}):
            for x,v in blocks(b,p):
                if (not w and x!=8)or(w and x==int(w[-1])):continue
                extend(v,c if p==h else h,w+str(x),first or (p,v))
    extend(GOALS[tag],bag[1],'',None)
    by=defaultdict(lambda:defaultdict(list))
    for w,actions in sorted(opts.items()):
        if len(actions)==1:by[w[:3]][next(iter(actions))].append(w[3:])
    return by

def match(graph):
    owner={}
    def augment(o,seen):
        for y in graph[o]:
            if y in seen:continue
            seen.add(y)
            if y not in owner or augment(owner[y],seen):
                owner[y]=o
                return True
        return False
    for o in graph:augment(o,set())
    return owner

def explore(tag):
    us=sorted({u for _,u,_ in cases(tag)})
    options={u:pool(tag,u)for u in us}
    rows=sorted(set.intersection(*(set(x)for x in options.values())))
    graph={o:list(product(*(combinations(sorted(options[u][o]),2)for u in us)))for o in rows}
    result=match(graph)
    print(tag,us,'rows with a pair per column',sum(map(bool,graph.values())),
          'edges',sum(map(len,graph.values())),'static matching',len(result))
    save(tag+'-pool',([u,o,a,b]for u in us for o,tab in sorted(options[u].items())for a,b in sorted(tab.items())))
    selected=defaultdict(lambda:defaultdict(set))
    for o,u,s in cases(tag):
        a,=[a for a,t in options[u][o].items()if s in t]
        selected[o][u].add(a)
    picks={o:tuple(tuple(sorted(r[u]))for u in us)for o,r in selected.items()}
    assert all(y in graph[o]for o,y in picks.items())
    assert len(set(picks.values()))==len(picks)<=len(result)

if __name__=='__main__':
    for tag in BAGS:explore(tag)
