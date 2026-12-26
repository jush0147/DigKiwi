"""Post hoc diagnostics. Hindsight inputs never enter the three players."""
from public7 import *

def cases(src):
    for r in csv.DictReader((src/'exit.csv').open()):
        if r['arm']!='guard' or int(r['high'])>=int(r['best_pair']):continue
        i=int(r['i'])
        ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        c=ev['first']
        u=c['t']
        kept=(ev['kept'] or ev['single'])['trace']
        raw=gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()
        tape=[json.loads(v)['observation'] for v in raw[u:u+13]]
        base=tape[0]['remaining']
        q=''.join(o['current'] for o in tape[:12])+''.join([tape[12]['current'],*tape[12]['next']])
        h={}
        for o in tape:
            for j,row in enumerate(o['rows'][:o['garbage_rows']][::-1]):
                ix=base-o['remaining']+j
                s=str((row^1023).bit_length()-1)
                assert h.setdefault(ix,s)==s
        holes=''.join(h[x] for x in range(len(h)))
        k=base-tape[-1]['remaining']
        assert k==int(r['best_pair']) and all(x!=y for x,y in zip(holes,holes[1:]))
        for j in [7,6,5,4,3,2,1,0,-1]:
            o=kept[max(j,0)][0]
            d=base-o['remaining']
            g=o['garbage_rows']
            cap=o['rows'][g:]
            while cap and not cap[-1]:cap.pop()
            n,limit=(c['need'],c['limit']) if j>=0 else (0,0)
            job=(n,limit,max(j,0),d,holes[:k],q[:12],o['hold'],g,len(cap),*cap)
            yield i,j,o,job,q,holes

def retro(src,build,dst,tight=False):
    data=list(cases(src))
    name='retro'
    if tight:
        name='tight'
        wanted={(int(r['i']),int(r['j'])) for r in csv.DictReader((dst/'retro.csv').open()) if r['result']=='unresolved'}
        data=[r for r in data if r[:2] in wanted]
    def chunk(batch):
        return subprocess.check_output([build/'retro-build/retro']+(['tight'] if tight else []),input=encode([*rules(),*(c[3] for c in batch)]),text=True)
    with ThreadPoolExecutor(4) as pool:
        raw=''.join(pool.map(chunk,[data[i:i+1] for i in range(len(data))] if tight else [data[i:i+9] for i in range(0,len(data),9)]))
    dump(dst/(name+'.gz'),raw.encode())
    records=[];jobs=[];proofs=[];counts=defaultdict(Counter)
    for (i,j,o,job,q,holes),line in zip(data,raw.splitlines(),strict=True):
        n,limit,t,d,h,_,*_=job
        a,v,*more=line.split()
        outcome='excluded' if a=='0' else 'witness' if more[0]=='1' else 'unresolved'
        rec=dict(i=i,j=j,goal=len(h),result=outcome,nodes=int(v),walk=int(more[1]) if more else 0,route=' '.join(more[2:]))
        records.append(rec);counts[j][outcome]+=1
        if outcome=='witness':
            assert len(more[2:])<=12-t
            jobs.append([o,t,d,q,holes,more[2:],len(h),n,limit,[]])
            proofs.append([i,j,jobs[-1][-1]])
    print(dict(counts),flush=True)
    table(dst/(name+'.csv'),records)
    # Generate a one-lock replay at a time with the observed garbage tail.
    for a in range(12):
        active=[z for z in jobs if a<len(z[5])]
        if not active:break
        batch=[(z[0],'',[z[5][a]]) for z in active]
        for z,(moves,g,held) in zip(active,check(batch),strict=True):
            o,t,d,q,holes,path,k,n,limit,keys=z
            m,=moves
            assert q[t:t+6]==o['current']+''.join(o['next'])
            keys.append(m['keys'])
            b=o['rows'][:]
            for y,x in m['cells']:
                assert not b[y]>>x&1
                b[y]|=1<<x
            cap=[r for r in b[o['garbage_rows']:] if r!=1023]
            while cap and not cap[-1]:cap.pop()
            assert [v for v in cap if v]==m['cap'] and g+len(cap)<=20
            t+=1;d+=m['digs']
            if t>=limit:assert d>=n
            if t>=7:assert d>=5
            if len(path)==a+1:assert d==k
            rows=[1023^(1<<int(v)) for v in holes[d:d+g]]
            while len(rows)<g:rows.append(1022 if rows[-1]!=1022 else 1021)
            z[1],z[2]=t,d
            z[0]=dict(o,current=q[t],next=list(q[t+1:t+6]),hold=held,locked=o['locked']+1,
                remaining=o['remaining']-m['digs'],rows=rows[::-1]+cap+[0]*(20-g-len(cap)),garbage_rows=g)
    dump(dst/(name+'-keys.gz'),json.dumps(proofs).encode())
    print(len(proofs),'paths',sum(len(p[-1]) for p in proofs),'moves',flush=True)
if __name__=='__main__':retro(*map(Path,sys.argv[1:4]),tight=len(sys.argv)>4)
