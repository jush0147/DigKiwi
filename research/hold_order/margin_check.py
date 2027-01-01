"""Recheck policies, information, and all apparent T gains in game 13."""
from recheck import games,advance,holes,emit,TYPES,sys,json,permutations,Counter
from witness import landings
from make import poses
from report import stream

forms=dict(poses())
arms='naive routed informed tight expanded second third full'.split()

def cap(o):
    a=o['rows'][o['garbage_rows']:]
    while a and not a[-1]:a.pop()
    return a

def jobs():
    o=list(stream('wide'))[13][10]['observation']
    for v in permutations('IZJL'):
        w=''.join(v)
        yield '@'+w,o['hold'],cap(o),holes(o)[:9],o['current']+''.join(o['next'])+w

def blocked(o,steps,gravity):
    # A relaxation even with gravity=True. Give every unit fall, ignore
    # time, key limit and the need to spawn a Current pre-swap.
    rows=o['rows']
    g=o['garbage_rows']
    H=holes(o)
    for j,(p,r,x,y) in enumerate(steps):
        cells=tuple((g+y+i,k)for i,b in enumerate(forms[p,r,x])for k in range(10)if b>>k&1)
        if cells[-1][0]>=20:return 'height'
        if cells not in landings(tuple(rows),g,TYPES[p],gravity):
            return f'lock {j+1} {TYPES[p]}'
        b=rows.copy()
        for i,k in cells:b[i]|=1<<k
        d=b[:g].count(1023)
        assert d==int(y<0)
        H=H[d:]
        a=[v for v in b[g:]if v!=1023]+[0]*b.count(1023)
        g=9 if 1023 not in b else max(3,g-1)if d else g
        if any(a[20-g:]):return 'refill'
        rows=[1023^(1<<k) for k in reversed(H[:g])]+a[:20-g]
    candidates=landings(tuple(rows),g,'T',gravity)
    if all(c[0][0]!=g-1 for c in candidates):return 'lock 11 T'
    return 'ok'

def explain(o,v,log,raw):
    relaxed={s[0][1:]:s[-1][:-1]for s in map(str.split,open(log))}
    assert relaxed.keys()==v['score'].keys()
    gaps={w for w,s in relaxed.items()if set(s)!=set(v['score'][w])}
    assert all(set(relaxed[w])==set(v['score'][w])|{'T'} for w in gaps)
    assert all('Z' not in s for s in relaxed.values())
    seen=Counter()
    types=[Counter(),Counter()]
    for s in map(str.split,open(raw)):
        w=s[0][1:]
        if w not in gaps:continue
        seen[w]+=1
        path=[tuple(map(int,s[k:k+4])) for k in range(1,len(s),4)]
        assert len(path)==10
        for g in (0,1):
            types[g][blocked(o,path,bool(g))]+=1
    assert set(seen)==gaps and types[0]['ok']==0
    return dict(upper=sum(map(len,relaxed.values())),paths=seen,discrete=types[0],gravity=types[1])

def check(filename,log,raw):
    data=iter(map(json.loads,open(filename)))
    report=[]
    counts=Counter()
    for i,s,tr,end,wins in games():
        for v in wins:
            if v['m']!=4:continue
            for h in v['scores'][0]['holds']:
                if h not in v['pool']:continue
                r=next(data)
                t=v['t']
                assert (i,t,h,v['pool'])==(r['i'],r['t'],r['h'],r['pool'])
                o=tr[t]['observation']
                coords=holes(o)
                if i==13 and t==10 and h=='Z':sample=explain(o,r,log,raw)
                record=dict(i=i,t=t,h=h,paths=r['paths'])
                words={''.join(a)+c for a in permutations(v['pool'])for c in TYPES}
                assert len(words)==168
                for name in arms:
                    prefix={}
                    hit=0
                    seen=set()
                    for item in r[name]['scripts']:
                        w=item['word']
                        assert w not in seen
                        seen.add(w)
                        q=o['current']+''.join(o['next'])+w+TYPES.replace(w[4],'')+TYPES
                        keys=item['keys']
                        assert len(keys) in (10,11)
                        hit+=len(keys)-10
                        a=o
                        for j,step in enumerate(keys):
                            obs=w[:min(j,4)] if name in ('naive','routed') and j<10 else w[:j]
                            assert prefix.setdefault((j,obs),step)==step
                            a=advance(a,step,q[j:],coords[o['remaining']-a['remaining']:])
                            counts['locks']+=1
                            if j==9:
                                assert a['hold']==h and o['remaining']-a['remaining']==8
                                assert ','.join(map(str,[h,a['garbage_rows'],*cap(a)]))==item['end']
                            if j==10:
                                assert w[4] in r['score'][w[:4]] and o['remaining']-a['remaining']==9
                        counts['scenarios']+=1
                    assert seen==words and hit==r[name]['wins']
                    record[name]=hit
                record['oracle']=r['total']
                report.append(record)
    assert next(data,None) is None
    names=arms+['oracle']
    total={name:sum(x[name]for x in report)for name in names}
    return dict(**counts,totals=total,case13=sample,rows=report)

if __name__=='__main__':
    if sys.argv[1]=='input':emit(jobs())
    else:print(json.dumps(check(*sys.argv[2:]),indent=2))
