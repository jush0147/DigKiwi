"""Paired, start-weighted comparisons of the frozen policies."""
from experiment import *
import score7
from measure import estimate, multiplicities

def compare(src,build,dst,dev=False):
    dst.mkdir(parents=True,exist_ok=True)
    if not dev:score7.score(src,build,dst)
    parent=src if dev else dst
    rows=list(csv.DictReader((parent/'games.csv').open()))
    assert len(rows)==64
    def one(z):
        i,tape=z
        row=rows[i]
        assert int(row['i'])==i
        ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        fc=None
        if ev:
            c=ev['first']
            o=tape[c['t']]['observation']
            fc=forecast(o,c,build,True)
            if dev:assert fc==forecast(o,c,build)
            else:assert fc==ev['forecast']
        use=int(bool(fc and fc['select']))
        fast=int(bool(fc and fc['fast']['use']))
        arm='single' if use else 'wide'
        data=dict(i=i,seed=row['seed'],t=row['t'],eligible=int(bool(fc)),select=use,fast=fast,worlds=fc and fc['worlds'],
                  q_w=fc and fc['wide'][0],upper_w=fc and fc['wide'][1],q_s=fc and fc['single'][0],
                  upper_s=fc and fc['single'][1],oracle_w=fc and fc['wide'][2],oracle_s=fc and fc['single'][2])
        for k in ('','_status','_d7','_d10','_d12'):
            for name in ('wide','single','guard'):data[name+k]=row[name+k]
            data['pick'+k]=row[arm+k]
            data['bounded'+k]=row[('single' if fast else 'wide')+k]
        return data
    with ThreadPoolExecutor(4) as p:sample=list(p.map(one,tapes(src)))
    table(dst/'picks.csv',sample)
    n=len(sample)
    m=multiplicities(n)
    elig=np.array([v['eligible'] for v in sample])
    use=np.array([v['select'] for v in sample])
    fast=np.array([v['fast'] for v in sample])
    out=dict(fast=int(fast.sum()),n=n,eligible=int(elig.sum()),select=int(use.sum()),policies={},contrasts={})
    for name in ('wide','single','guard','pick','bounded'):
        a=np.array([int(v[name]) for v in sample])
        out['policies'][name]=dict(mean=float(a.mean()),median=float(np.median(a)),best=int(a.min()),
           outcomes=Counter(v[name+'_status'] for v in sample),
           hits={k:int(np.sum(a<=k)) for k in (175,170,165,159,156)})
    for k in ('_d7','_d10','_d12',''):
        def arr(x):return np.array([int(v[x+k]) for v in sample])
        g=arr('single')-arr('wide')
        x=g*use
        assert np.all(x==arr('pick')-arr('wide'))
        if elig.sum():
            match=x.mean()-use.sum()/elig.sum()*(elig*g).mean()
            boot=((m@x)-(m@use)/np.maximum(1,m@elig)*(m@(elig*g)))/n
            ref=dict(mean=float(match),ci=np.quantile(boot,[.025,.975]).tolist())
        else:ref=dict(mean=0.,ci=[0.,0.])
        def summary(v):
            z=estimate(list(range(n)),v)
            return dict(mean=z['mean'],ci=z['ci'],signs=[int(sum(np.sign(v)==s)) for s in (-1,0,1)])
        out['contrasts'][k[1:] or 'pieces']=dict(pick_minus_matched=ref,
            bounded_minus_wide=summary(g*fast),bounded_minus_pick=summary(g*(fast-use)),pick_minus_wide=summary(x),
            pick_minus_single=summary(x-g),selected_total=int(x.sum()),eligible_total=int((g*elig).sum()))
    out['zero_upper_one_sided_95']=1-0.05**(1/n)
    (dst/'decision.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out)
if __name__=='__main__':compare(*map(Path,sys.argv[1:4]),dev=len(sys.argv)>4)
