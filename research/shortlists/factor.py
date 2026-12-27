"""Cross visible hole positions 3–4 with visible source positions 5–6."""
from boards import *
from functools import reduce
from operator import or_
def weight(x):
    return 1 if x in '09' else 2
def cross(root):
    # 272 = 16*17 clears the denominator of the last draw.
    i,t,(h,*rest)=root
    for a in '0123456789':
        if h[1]==a:continue
        for y in '0123456789':
            if y!=a:
                yield (i,t,(h[:2]+a+y,*rest)),weight(a)*weight(y)*272//(18-weight(a))
def parse(line,upper=False):
    raw,z=line.split(' | ')
    moves={}
    for v in raw.split()[1:]:
        name,val=v.split('=')
        b=int(val.split('/')[-1 if upper else 0])
        if b:moves[name]=b
    union=reduce(or_,moves.values(),0)
    assert union==int(z.split()[2 if upper else 1])
    return moves,union
def maxima(masks):
    z=set(masks)
    return [v for v in z if v and not any(v!=b and (v&b)==v for b in z)]
def metrics(moves,cost):
    pool=maxima(moves.values())
    u=reduce(or_,pool,0)
    full=cost(u)
    if not u:return (0,)*6
    high=max(cost(v) for v in pool)
    two=max(cost(x|y) for x in pool for y in pool)
    # incompatible success pairs after two independent draws of
    # the missing input, keeping the observed input fixed.
    clash=0
    if len(pool)>1:
        for k in indices(u):
            both=reduce(or_,(v for v in pool if v>>k&1),0)
            clash+=cost(1<<k)*cost(u^both)
    return full,high,two,full*full,clash,2*full*(cost(-1)-full)

def summarize(root,lines,upper):
    i,t,(h,q,held,mask,*_)=root
    pairs=list(indices(mask))
    n=len(pairs)
    trans={j:defaultdict(int) for j in pairs}
    holes=Counter()
    weights=Counter()
    static=Counter()
    for x,((_,_,a),scale) in enumerate(cross(root)):
        m,u=parse(lines[x],upper)
        assert not u&~mask
        weights[scale]|=1<<x
        for action,v in m.items():
            for j in indices(v):trans[j][action]|=1<<x
            static[action]+=scale*v.bit_count()
        for k,v in enumerate(metrics(m,lambda b:(mask&b).bit_count())):holes[k]+=scale*v
    total=sum(k*v.bit_count() for k,v in weights.items())
    assert total==272*(18-weight(h[1]))
    def mass(b):return sum(k*(v&b).bit_count() for k,v in weights.items())
    pieces=Counter()
    for m in trans.values():
        for k,v in enumerate(metrics(m,mass)):pieces[k]+=v
    assert pieces[0]==holes[0]
    d=total*n
    r=dict(i=i,t=t,den=d,full=holes[0],fixed=max(static.values(),default=0))
    for name,z,w in [('holes',holes,n),('pieces',pieces,total)]:
        r[name+'1']=z[1];r[name+'2']=z[2]
        r[name+'Den']=w*d
        r[name+'Both']=z[3];r[name+'Clash']=z[4];r[name+'Flip']=z[5]
    return r
def crossed(b,s,d,n):
    roots=[r for r in inputs(s,n) if r[1] in (24,55,86,117)]
    jobs=[v for r in roots for v,_ in cross(r)]
    d.mkdir(exist_ok=True,parents=True)
    blob=list(batch(b,jobs,['fast']))
    assert len(blob)==81*len(roots)
    dump(d/'cross.gz',('\n'.join(blob)+'\n').encode())
    print('cross',len(roots),len(jobs),sum('/' in l for l in blob),flush=True)
    for up in (False,True):
        out=[summarize(root,blob[81*i:81*(i+1)],up) for i,root in enumerate(roots)]
        table(d/('cross_hi.csv' if up else 'cross.csv'),out)
        print({k:round(sum(z[k]/z['den'] for z in out)/len(out),6)
               for k in ['full','fixed','holes1','holes2','pieces1','pieces2']})
        for a in ['holes','pieces']:
            print(a,sum(z[a+'Clash']/z[a+'Den'] for z in out)/sum(z[a+'Both']/z[a+'Den'] for z in out),
                  sum(z[a+'Flip']/z[a+'Den'] for z in out)/len(out))
if __name__=='__main__':crossed(*map(Path,sys.argv[1:4]),int(sys.argv[4]))
