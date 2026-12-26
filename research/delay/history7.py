"""Census by game, lock and active deadline. Reuse only the previous panel."""
from follow7 import *
from itertools import product

def compress(pairs):
    # (remaining digs, remaining preps). A dominates B iff A needs
    # at least as many digs with at most as many preparations.
    return sorted((n,p) for n,p in set(pairs) if not any(
        n<=m and p>=q and (m,q)!=(n,p) for m,q in pairs))

def prove():
    # Exhaust all possible six-lock histories and subsets of active anchors.
    tries=0
    for hist in product((0,1),repeat=6):
        options=[(5-sum(hist[j:]),2-(6-j-sum(hist[j:]))) for j in range(7)]
        options=[(n,p) for n,p in options if n>0 and p>=0]
        for pick in product((0,1),repeat=len(options)):
            chosen=[a for a,b in zip(options,pick) if b]
            order=compress(chosen)
            assert len(order)<=3
            for q in product((0,1),repeat=7):
                def accepts(goals):
                    return all(sum(q[:n+p])>=n for n,p in goals)
                assert accepts(chosen)==accepts(order)
                tries+=1
    return tries

def check_data(build,src):
    def one(z):
        i,tape=z
        pairs=list(visits(tape))
        for name in ['dev','track']:
            raw=gzip.decompress((src/name/f'{i:02}.gz').read_bytes()).decode()
            if name=='track':pairs=[v for k,v in stages(tape,a)]
            assert solve(build,pairs,['full'])==raw,(i,name)
            if name=='dev':a=list(anchors(tape,raw))
    with ThreadPoolExecutor(4) as p:list(p.map(one,tapes(OLD)))

def digest(src,dst):
    dst.mkdir(parents=True,exist_ok=True)
    c=defaultdict(list)
    anchors_live={}
    future={}
    visits5=[]
    for i,o,d,m,acts,w,n in scan(src/'dev'):
        t=o['locked']
        row=dict(i=i,t=t,mask=m,wide=w.token,lo=w.lo,hi=w.hi,actual=n,total=len(acts),
                 ambiguous=sum(a.lo!=a.hi for a in acts),choice=int(both(acts)),
                 prep=sum(a.lo==m and not a.dig for a in acts),dig=sum(a.lo==m and a.dig for a in acts),
                 prep_union=union(a for a in acts if not a.dig),dig_union=union(a for a in acts if a.dig))
        visits5.append(row)
        if w.lo==m:anchors_live[i,t]=n
        if not both(acts):continue
        for b,name in enumerate(('prep','dig')):
            if row[name] and not row[('dig','prep')[b]+'_union']:
                c[name].append((i,t))
                if w.dig!=b:c[name+'_missed'].append((i,t))
                elif w.lo==m:
                    c[name+'_taken'].append((i,t))
                    if n>=5:c[name+'_delivered'].append((i,t))
    losses=[]
    for i,(t,j),(o,d,n,k),acts,w in events(src/'dev',src/'track'):
        u=t+j
        assert anchors_live.pop((i,t))<5 and not w.possible and any(a.old for a in acts)
        m=request(o,d)[5]
        assert 0<=k-n<=2
        if k-n==2:assert not w.hi
        saved=[a for a in acts if a.joint==m]
        share=[a for a in acts if a.old and a.lo==m]
        if o['garbage_rows']<5:kind='ineligible'
        elif not any(a.lo==m for a in acts):kind='no_guarantee'
        elif saved:kind='joint'
        else:
            assert not any(a.upper==m for a in acts)
            if not share:assert not any(a.possible and a.hi==m for a in acts)
            kind='trade'
        r=dict(i=i,anchor=t,offset=j,u=u,need=n,limit=k,mask=m,wide=w.token,lo=w.lo,hi=w.hi,
            kind=kind,old=sum(a.old for a in acts),shared=len(share),joint=len(saved),
            max_upper=max(a.upper.bit_count() for a in acts),example=share[0].token if share else None)
        losses.append(r)
        def add(key):c[key].append((i,u))
        add(kind)
        if w.lo==m:add(kind+'_wide')
        if kind=='trade':
            add('shared' if share else 'separate')
            if not r['max_upper']:
                add('exclusive')
                if share:add('exclusive_shared')
        if kind=='joint' and o['remaining']>=20:add('trial')
        if any(a.old and not (w.hi&~a.joint) for a in acts):add('keeps_rolling')
    assert all(v>=5 for v in anchors_live.values())
    def stats(v):return [len(v),len(set(v)),len(set(i for i,u in v))]
    report=dict(histories=prove(),visits=len(visits5),actions=sum(r['total'] for r in visits5),
                gap=sum(r['ambiguous'] for r in visits5),delivered=len(anchors_live),losses=len(losses),
                offsets=Counter(r['offset'] for r in losses),past_prep=Counter(2+r['need']-r['limit'] for r in losses),
                groups={k:stats(v) for k,v in sorted(c.items())})
    print(report)
    table(dst/'visits.csv',visits5)
    table(dst/'losses.csv',losses)
    (dst/'history.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    src,dst=map(Path,sys.argv[1:3])
    digest(src,dst)
    if len(sys.argv)>3:check_data(Path(sys.argv[3]),src)
