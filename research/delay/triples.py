from history7 import *

def states(b):
    for i,tape in tapes(OLD):
        a=list(anchors(tape,gzip.decompress((b/'dev'/f'{i:02}.gz').read_bytes()).decode()))
        raw=gzip.decompress((b/'track'/f'{i:02}.gz').read_bytes()).decode()
        stops={t:j for (t,j),job,acts,w in records(tape,a,raw)}
        active=defaultdict(dict)
        for (t,j),(o,d,n,k) in stages(tape,a):
            if j<=stops.get(t,7):active[t+j][n,k-n]=t
        for u,pending in sorted(active.items()):
            order=compress(list(pending)+[(5,2)])
            if len(order)<3:continue
            o,d=(tape[u][q] for q in ('observation','decision'))
            if o['garbage_rows']<5:continue
            (a,p),(b0,q),(n,r)=order
            assert (p,q,n,r)==(0,1,5,2)
            yield i,u,o,d,a,b0,[pending[a,0],pending[b0,1],u]

def target(a,b):
    return '1'*a+'0'+'1'*(b-a)+'0'+'1'*(5-b)

def triples(src,build,dst):
    cases=list(states(src))
    batch=[(a,b,*request(o,d)[2:-4]) for i,u,o,d,a,b,h in cases]
    raw=subprocess.check_output([build/'three'],text=True,input=encode([*rules(),*batch]))
    groups=raw.split('@\n')
    assert not groups.pop()
    dump(dst/'triple.gz',raw.encode())
    counts=Counter()
    records=[];probe=[];jobs=[]
    for (i,u,o,d,a,b,h),group in zip(cases,groups,strict=True):
        counts['eligible']+=1
        moves=defaultdict(dict)
        for line in group.splitlines():
            label,*routes=line.split(' | ')
            k,tok=label.split()
            moves[int(k)][tok]={s.split()[0]:s.split()[1:] for s in routes}
        if not all(k in moves for k in (3,5,6)):continue
        counts['pairs']+=1
        if 7 in moves:
            counts['triple']+=1
            continue
        share=set(moves[3])&set(moves[5])&set(moves[6])
        if share:counts['shared']+=1
        req=target(a,b)
        hole,_,held,g,n,*cap=query(o,5)
        record=dict(i=i,t=u,anchors=h,first=a,second=b,demand=req,same=sorted(share),upper={},routes={})
        letters=sorted(set(p[0] for p in words(o)))
        for p in letters:
            probe.append((req,hole,o['current']+''.join(o['next'])+p,held,n,*cap))
        record['letters']=letters
        for k in (3,5,6):
            tok=min(share or set(moves[k]))
            data=moves[k][tok]
            assert sorted(data)==letters
            record['routes'][k]=data
            for p,v in data.items():
                assert v[0]==tok
                jobs.append((o,p,v))
        records.append(record)
    if probe:
        res=iter(subprocess.check_output([build/'outer7'],input=encode(probe),text=True).splitlines())
        play=check(jobs)
        for r in records:
            r['upper']={p:list(map(int,next(res).split())) for p in r['letters']}
            if not all(v[0] for v in r['upper'].values()):counts['refuted']+=1
            if not any(v[0] for v in r['upper'].values()):counts['excluded_all']+=1
            for k,data in r['routes'].items():
                for p,v in data.items():
                    steps,g,h=next(play)
                    digs=[s['digs'] for s in steps]
                    for j,n in enumerate((r['first'],r['second'],5)):
                        if k>>j&1:assert sum(digs[:n+j])>=n
        assert next(res,None) is None and next(play,None) is None
    print(counts)
    (dst/'triples.json').write_text(json.dumps(dict(counts=counts,records=records),indent=2)+'\n')

if __name__=='__main__':triples(*map(Path,sys.argv[1:]))
