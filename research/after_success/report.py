"""Aggregate by original game, preserving the full denominator."""
from pathlib import Path
from statistics import NormalDist
import numpy as np
import sys,csv,json

def wilson(k,n):
    z=NormalDist().inv_cdf(.975)
    mid=(k+z*z/2)/(n+z*z)
    rad=z*(k*(1-k/n)+z*z/4)**.5/(n+z*z)
    return [max(0.,mid-rad),min(1.,mid+rad)]

def summarize(e,s,d):
    obs=list(map(json.loads,(e/'cases.jsonl').read_bytes().splitlines()))
    times=json.loads((e/'times.json').read_bytes())
    games=list(csv.DictReader((s/'games.csv').open()))
    n=len(games)
    assert n==128 and [int(v['i'])for v in games]==list(range(n))
    score=[int(z['pieces']) if z['status']=='finish' else 241 for z in games]
    events=[(z,p)for z in obs for p in z['pairs']]
    def metrics(k,z,p):
        a,b=z['result'][p['x']],z['result'][p['y']]
        split=bool(p['delta'])
        return {'pairs':True,'split':split,'equal_reach_split':p['same'] and split,
                'upper_tie_split':p['du']==0 and split,
                'wide_split':p['wide'] and split,
                'wide_below':p['wide'] and max(a['keep'],b['keep'])>z['result'][z['wide']]['keep'],
                'certified':a['l']>b['h'] or b['l']>a['h'],
                'same_first_piece_split':p['x'][0]==p['y'][0] and split,
                'upper_reverse':p['du']*p['delta']<0}[k]
    def size(a):
        j=len(set(z['i']for z,p in a))
        return dict(pairs=len(a),positions=len(set((z['i'],z['t']) for z,p in a)),
                    starts=j,rate=j/n,ci=wilson(j,n))
    def select(f):
        return [(z,p)for z,p in events if f(z,p)]
    cats={k:select(lambda z,p:metrics(k,z,p))for k in
          'pairs split equal_reach_split upper_tie_split wide_split wide_below certified same_first_piece_split upper_reverse'.split()}
    for k in ['tempo','height','hold','mass','cap','all',1,2,3,4]:
        name=k if isinstance(k,str) else 'bottom'+str(k)
        cats[name]=select(lambda z,p:k in p['eq'])
        cats[name+'_split']=select(lambda z,p:k in p['eq'] and p['delta'])
    summary={k:size(v)for k,v in cats.items()}
    rows=[dict(i=i,eligible=sum(v[0]==i for v in times),pieces=score[i],
               **{k:sum(z['i']==i for z,p in v)for k,v in cats.items()})for i in range(n)]
    with (d/'counts.csv').open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    assert sum(v['eligible']for v in rows)==len(times)
    sample=np.random.default_rng(30785).integers(n,size=(10000,n))
    a,b=[np.array([v[k]for v in rows])[sample].sum(1)for k in ['certified','split']]
    assert np.all(a<=b)
    def dist(x):
        return dict(n=len(x),sum_us=sum(x),q_us=np.quantile(x,[.5,.95,.99,1]).tolist() if x else [])
    arms=[x for z in obs for x in z['result'].values()]
    base=dict(mean=sum(score)/n,best=min(score),failed=score.count(241),zero=1-.05**(1/n),
              hits={k:sum(v<=k for v in score)for k in [156,159,165,170,175]})
    def ratio(x,y):return x/y if y else None
    r=dict(games=n,baseline=base,eligible=len(times),primary=summary['mass_split'],
           certification=dict(rate=ratio(len(cats['certified']),len(cats['split'])),kept=int((b>0).sum()),
             ci=np.quantile(a[b>0]/b[b>0],[.025,.975]).tolist() if (b>0).any() else []),
           by_pair=summary,arms=dict(total=len(arms),early=sum(v['early'] for v in arms),
             exact_bounds=sum(v['l']==v['h']for v in arms),static_high=sum(v['h']>v['keep']for v in arms),
             straight_low=sum(v['l']<v['keep']for v in arms),tradeoff=sum(v['free']>v['keep']for v in arms),
             price_of_information=sum(v['free']<v['upper']for v in arms)),
           time=dict(screen=dist([v[2]for v in times]),exact=dist([v[3]for v in times if v[3]])))
    (d/'report.json').write_text(json.dumps(r,indent=1)+'\n')
    print(r['baseline'],r['primary'],r['certification'],r['arms'],r['time'])
    for k in ['pairs','split','all_split','equal_reach_split','wide_below','certified']:print(k,summary[k])

if __name__=='__main__':summarize(*map(Path,sys.argv[1:4]))
