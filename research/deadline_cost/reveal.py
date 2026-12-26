"""Fold all feasible three-lock prefixes, separately from the ten-lock DP."""
from witness import *

def audit(build,dst):
    i,o,d,c=next(v for v in old() if v[0]==60)
    first=c['move']
    job=packet(o,7,choices=[first])
    requests=[(*job[:10],delay,roof,*job[10:]) for roof in range(4,9) for delay in range(1,7)]
    ans=subprocess.check_output([build/'height','proof'],input=encode([*rules(),*requests]),text=True)
    full=subprocess.check_output([build/'height','proof','full'],input=encode([*rules(),*requests]),text=True)
    def timing_free(s):return [r if not r.startswith('@') else r.split()[1] for r in s.splitlines()]
    assert timing_free(ans)==timing_free(full)
    word=suffix(pool(o))
    h,_,a,g,n,*cap=query(o,7)
    request3=(h,o['current']+''.join(o['next']),a,g,n,*cap,first,*word)
    raw=subprocess.check_output([build/'third'],text=True,input=encode([*rules(),request3]))
    (dst/'prefixes.txt').write_text(raw)
    actions=defaultdict(dict)
    for line in raw.splitlines():
        r,l,m1,m2,m3,mask=line.split()
        assert m1==first
        actions[int(r),int(l)][m2,m3]=int(mask)
    def masks(depth):
        return [sum(1<<j for j,x in enumerate(word) if x[:depth]==key)
                for key in sorted(set(x[:depth] for x in word))]
    def value(menu,k):
        # Sum over information before move two. Within each class choose
        # the best move two. Split again before move three.
        return sum(max((sum(max(((x&y&b).bit_count() for (u,v),b in menu.items() if u==a),default=0)
                     for y in masks(2 if k<=2 else 0)) for a in {u for u,v in menu}),default=0)
                     for x in masks(1 if k==1 else 0))
    rows=[];replay=[];routes=[]
    for req,r in zip(requests,parse10(ans),strict=True):
        k,roof=req[10:12]
        low,hi,oracle,oc=scores(r,first)
        menu=actions[roof,1]
        total=0
        for v in menu.values():total|=v
        assert total.bit_count()==oc
        if k<=3:assert hi==value(menu,k) and low==value(actions[roof,2],k)
        if k>=3:assert hi<=value(menu,3)
        assert low==hi
        data=r.paths.get(first,{})
        assert len(data)==low
        compatible(data)
        assert len({tuple(m[:k]) for m in data.values()})<=1
        routes.append(dict(k=k,roof=roof,paths=data))
        for w,v in data.items():replay.append((o,w,v))
        rows.append(dict(height=roof,fixed=k,constructive=low,upper=hi,clairvoyant=oracle,
                         upper_clairvoyant=oc,distinct_third=len({m[2] for m in data.values()})))
    checks=check(replay)
    for item in routes:
        for word,m in item["paths"].items():
            steps,g,held=next(checks)
            assert all(len(s["cap"])<=item["roof"] for s in steps)
            assert [j for j,s in enumerate(steps,1) if s['digs']][4:]==[8,9,10]
    assert next(checks,None) is None
    dump(dst/'routes.gz',json.dumps(routes).encode())
    table(dst/'heights.csv',rows)
    print(len(replay),len(raw.splitlines()),[r for r in rows if r['fixed']==2])
if __name__=='__main__':audit(*map(Path,sys.argv[1:]))
