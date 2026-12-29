"""Preregistered block contrasts. Keep game pairs intact in bootstrap samples."""
import csv,gzip,json,sys
from pathlib import Path
import numpy as np

def run(src,prices,out):
    seeds=json.loads((src/'draw.json').read_bytes())['seeds']
    assert len(seeds)==64 and len(set(seeds))==64
    out.mkdir(exist_ok=True,parents=True)
    fields=('supply','edge','area','both','actual')
    def price(a,i):
        return json.loads((prices/f'{a}{i:02}.json').read_bytes())
    rows=[];raw=[];blocks=[]
    for k in range(32):
        a,b=2*k,2*k+1
        # matrix rows are pieces, columns holes
        w=[price('same',a),price('swap',a),price('swap',b),price('same',b)]
        for i,j in [(0,1),(2,3)]:
            p,q=w[i]['pieces'],w[j]['pieces']
            assert p.startswith(q) or q.startswith(p)
        for i,j in [(0,2),(1,3)]:
            assert w[i]['holes']==w[j]['holes']
        for j,x in enumerate(w):
            p=a+j//2
            h=a+j%2
            arm='same' if p==h else 'swap'
            tag=dict(block=k,arm=arm,p=p,h=h)
            rows.append(dict(tag,**{key:x[key][-1]for key in fields},
                             area_cpu_s=x['area_cpu_s'],both_cpu_s=x['both_cpu_s'],
                             decision_wall_us=x['decision_wall_us']))
            raw.append(dict(tag,**{key:x[key]for key in fields}))
        blocks.append([[x[f][-1] for x in w]for f in fields])
    with (out/'scores.csv').open('w')as f:
        csvout=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        csvout.writeheader()
        csvout.writerows(rows)
    (out/'prefixes.gz').write_bytes(gzip.compress(''.join(json.dumps(x,separators=(',',':'))+'\n'for x in raw).encode(),mtime=0))
    y=np.array(blocks,dtype=float)
    ix=np.random.default_rng(336156).integers(32,size=(10000,32))
    def score(x,b):
        return dict(estimate=float(x),ci95=np.quantile(b,[.025,.975]).tolist())
    def mean(x):return score(x.mean(),x[ix].mean(axis=tuple(range(1,x.ndim+1))))
    def corr(x,y):
        a=x.reshape(*x.shape[:-2],-1)
        b=y.reshape(*y.shape[:-2],-1)
        a=a-a.mean(-1,keepdims=True)
        b=b-b.mean(-1,keepdims=True)
        return (a*b).sum(-1)/np.sqrt((a*a).sum(-1)*(b*b).sum(-1))
    def panel(w):
        u,v,a,b,t=w.transpose(1,0,2)
        return dict(n=int(t.size),failures=0,means={f:mean(x)for f,x in zip(fields,[u,v,a,b,t])},
                    increments={k:mean(x)for k,x in zip(['edge','area','odd','remaining'],[v-u,a-v,b-a,t-b])},
                    odd_gains={str(int(z)):int((b-a==z).sum())for z in np.unique(b-a)},
                    correlation=score(corr(b,t),corr(b[ix],t[ix])),
                    minimum_B=int(b.min()),maximum_B=int(b.max()),best=int(t.min()),
                    hits={str(k):int((t<=k).sum())for k in [175,170,165,159,156]},
                    zero_upper_one_sided95=1-.05**(1/t.size))
    def swaps(x):
        aa,ab,ba,bb=x.T
        h=((aa-ab)**2+(ba-bb)**2)/4
        p=((aa-ba)**2+(ab-bb)**2)/4
        interaction=(aa-ab-ba+bb)**2/4
        assert np.all(h-p==(aa-ba)*(ab-bb)/-2+(aa-ab)*(ba-bb)/2)
        return dict(holes=mean(h),pieces=mean(p),difference=mean(h-p),interaction=mean(interaction))
    cost={}
    for key in ['area_cpu_s','both_cpu_s','decision_wall_us']:
        x=np.array([r[key] for r in rows])
        cost[key]=dict(sum=float(x.sum()),median=float(np.median(x)),max=float(x.max()))
    result=dict(same=panel(y[:,:,[0,3]]),swap=panel(y[:,:,[1,2]]),
                contrasts={k:swaps(y[:,fields.index(k)])for k in ['actual','both']},cost=cost)
    (out/'report.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result

if __name__=='__main__':run(*map(Path,sys.argv[1:4]))
