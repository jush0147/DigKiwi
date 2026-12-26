"""Rebuild a complete, motion-independent catalogue of five-lock ideals."""
from options import *
from collections import defaultdict

def prove(build,group):
    jobs=[]
    for u,(_,i,t,o,q,p) in sorted(group.items()):
        for a in obstruction(u):
            jobs.append((u,a,(format(a,'05b'),*q[:3],*q[4:])))
    raw=subprocess.check_output([build/'outer'],input=encode([r for _,_,r in jobs]),text=True)
    lost=set()
    counts=defaultdict(dict)
    for (u,a,_),line in zip(jobs,raw.splitlines(),strict=True):
        possible,count=map(int,line.split())
        if possible:lost.add(u)
        counts[u][a]=count
    return {u:dict(counts[u]) for u in group if u not in lost}

def atlas(build,records,dst):
    pool=defaultdict(list)
    for (i,t,act,o,_),(lo,hi,p) in records:
        if lo==hi:
            pool[lo].append(('equal_time/blind',i,t,o,query(o,5),p))
    assert set(pool)==set(ideals())
    for v in pool.values():
        v.sort(key=lambda z:(len(z[4]),sum(x.bit_count() for x in z[4][5:]),z[1],z[2]))
    # Two exceptions from a second historical archive, identified during development.
    for i,t in [(3,4),(39,82)]:
        group='option_value/results'
        o=json.loads(gzip.decompress((ROOT/group/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[t])['observation']
        q=query(o,5)
        u,v,p=decode(solve(build,[q],True).strip())
        assert u==v and len(pool[u])==1
        pool[u].append((group,i,t,o,q,p))
    result={}
    for attempt in range(3):
        g={u:v[attempt] for u,v in pool.items() if u not in result}
        for u,excluded in prove(build,g).items():
            name,i,t,o,q,p=g[u]
            assert query(o,5)==q
            result[u]=dict(archive=name,i=i,t=t,query=q,frontier=frontier(u),nodes=excluded,paths=p)
    assert set(result)==set(pool)
    proofs=prove(build,{u:(None,None,None,None,r['query'],None) for u,r in result.items()})
    assert proofs=={u:r['nodes'] for u,r in result.items()}
    raw=solve(build,[result[u]['query'] for u in sorted(result)],True)
    for u,line in zip(sorted(result),raw.splitlines(),strict=True):
        assert decode(line)==(u,u,result[u]['paths'])
    print('atlas',len(result),sum(len(r['nodes']) for r in result.values()),
        sum(sum(r['nodes'].values()) for r in result.values()))
    (dst/'atlas.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
