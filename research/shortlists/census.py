"""Complete action sets, exact cover numbers and restricted proposal rules."""
from factor import *
from swap import swap

def solve(moves,u):
    pool=maxima(moves.values())
    best=[]
    for k in range(1,len(pool)+1):
        best.append(max(reduce(or_,p).bit_count() for p in combinations(pool,k)))
        if best[-1]==u.bit_count():break
    assert (best or [0])[-1]==u.bit_count()
    return len(best),best[0] if best else 0,best[1] if len(best)>1 else u.bit_count()

def efficient(line):
    first,b=line.split(' | ')
    j,k,best,nodes=map(int,b.split())
    seq=[z.split('=') for z in first.split()[1:]]
    out={m:int(v) for m,v in seq}
    assert len(out)==len(seq)
    choose=[seq[i][0] for i in (j,k) if i>=0]
    assert best==reduce(or_,[out[v] for v in choose],0)
    assert best.bit_count()==max([0]+[(x|y).bit_count() for x in out.values() for y in out.values()])
    return out,best,nodes

def summarize_scan(r,line,scan):
    i,t,(h,q,held,mask,*_)=r
    actual=code(q[-2:])
    m,u=parse(line)
    a,v=parse(line,True)
    assert v&~mask==0 and all(x&a[k]==x for k,x in m.items())
    low,one,two=solve(m,u)
    high,_,_=solve(a,v)
    # Minima under the relaxed physics are reported separately.
    result=dict(i=i,t=t,n=mask.bit_count(),possible=u.bit_count(),relaxed=v.bit_count(),
                gap=int(m!=a),need=low,relaxed_need=high,one=one,two=two,
                realized=int(bool(u&actual)))
    if scan:
        # Independent reconstruction of the exact first-owner list.
        fresh={};owner={};seen=0
        for name,z in m.items():
            if z&~seen:
                fresh[name]=z&~seen
                owner[name]=z
                seen|=z
        assert seen==u
        for name,record in zip(['direct','two_new','refine'],scan,strict=True):
            opts,picked,nodes=efficient(record)
            if name=='direct':
                expected=dict([(z,actual) for z,w in m.items() if w&actual][:1])
            elif name=='two_new':expected=dict(list(fresh.items())[:2])
            else:expected=owner
            assert list(opts.items())==list(expected.items())
            result[name]=picked.bit_count()
            result[name+'_hit']=int(bool(picked&actual))
            result[name+'_nodes']=nodes
        assert result['direct_hit']==result['realized']
    return result

def census(b,s,d,n,scan=False):
    d.mkdir(exist_ok=True,parents=True)
    jobs=list(inputs(s,n))
    raw=list(batch(b,jobs,['fast']))
    dump(d/'atlas.gz',('\n'.join(raw)+'\n').encode())
    extra=[]
    if scan:
        extra=list(batch(b,jobs,['scan']))
        assert len(extra)==3*len(jobs)
        dump(d/'proposals.gz',('\n'.join(extra)+'\n').encode())
    data=[summarize_scan(r,l,extra[3*j:3*j+3]) for j,(r,l) in enumerate(zip(jobs,raw,strict=True))]
    table(d/'atlas.csv',data)
    print(s,len(data),Counter(z['need'] for z in data),sum(z['gap'] for z in data),flush=True)
    if scan:
        print({k:sum(z[k] for z in data) for k in ('realized','two_new_hit','refine_hit','direct_nodes','two_new_nodes','refine_nodes')})
        print({k:sum(z[k]/z['n'] for z in data)/len(data) for k in ('possible','one','two','two_new','refine')})
if __name__=='__main__':
    b,s,d=map(Path,sys.argv[1:4])
    census(b,s,d,int(sys.argv[4]),len(sys.argv)>5)
