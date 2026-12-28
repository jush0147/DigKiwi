"""All denominators include every registered start."""
from pathlib import Path
from statistics import NormalDist
import numpy as np
import sys,csv,json,gzip

def wilson(k,n):
    z=NormalDist().inv_cdf(.975)
    mid=(k+z*z/2)/(n+z*z)
    rad=z*(k*(1-k/n)+z*z/4)**.5/(n+z*z)
    return [max(0.,mid-rad),min(1.,mid+rad)]

def analyze(s,dest):
    obs=[json.loads(v) for v in gzip.open(s/'queries.gz')]
    times=json.loads((s/'times.json').read_bytes())
    games=list(csv.DictReader((s/'games.csv').open()))
    n=len(games)
    assert n==128 and [int(v['i'])for v in games]==list(range(n))
    assert [(z['i'],z['t'])for z in obs]==[tuple(v[:2])for v in times]
    score=[int(z['pieces']) if z['status']=='finish' else 241 for z in games]
    rows=[dict(i=i,pieces=score[i],queries=0) for i in range(n)]
    cat={}
    def track(key,z,m):
        if key not in cat:
            cat[key]=[0,0]
            for v in rows:v[key]=0
        cat[key][0]+=int(m)
        cat[key][1]+=int(m>0)
        rows[z['i']][key]+=int(m)
    for z in obs:
        rows[z['i']]['queries']+=1
        menu=z['menu']
        def moves(k,f):
            track(k,z,sum(f(x)for x in menu.values()))
        moves('positive',lambda x:True)
        moves('attain_S',lambda x:x['legal'][2]>0)
        moves('R_loss',lambda x:x['firstUpper']>x['legal'][0])
        moves('S_loss',lambda x:x['upper']>x['legal'][2])
        moves('trade',lambda x:x['legal'][1]<x['legal'][2])
        moves('joint_loss',lambda x:x['firstUpper']>x['legal'][0] or x['upper']>x['legal'][1])
        moves('reveal_R',lambda x:x['r'][2]>x['l'][2])
        moves('reveal_S',lambda x:x['legal'][2]>x['r'][2])
        moves('early_holes',lambda x:x['e'][2]>x['legal'][2])
        moves('early_word',lambda x:x['w'][2]>x['legal'][2])
        moves('gap_even_with_holes',lambda x:x['e'][2]<x['upper'])
        if not menu:continue
        def field(k):
            return {a:(v[k][2] if k!='upper' else v[k]) for a,v in menu.items()}
        def best(k):
            return max(field(k).values())
        def opt(k):
            v=field(k)
            return {a for a in menu if v[a]==max(v.values())}
        u,b=opt('upper'),opt('legal')
        w=z['wide']
        v=menu.get(w,dict(legal=[0,0,0]))
        def board(k,cond):track('board_'+k,z,cond)
        board('any_S',best('legal')>0)
        board('gap',best('upper')>best('legal'))
        board('disjoint',u.isdisjoint(b))
        board('bad_tie',bool(u-b and u&b))
        board('trade',max(m['legal'] for m in menu.values())[1]<best('legal'))
        board('wide_positive',w in menu)
        board('wide_inferior_S',v['legal'][2]<best('legal'))
        board('wide_upper_wrong',w in u and w not in b)
        board('wide_beats_upper',w in b and u.isdisjoint(b))
        for a,k in [('r','l'),('legal','r'),('legal','l'),('e','legal'),('w','legal')]:
            board(a+'_beats_'+k,best(a)>best(k))
    with (dest/'counts.csv').open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    summary={}
    for k,(m,j)in cat.items():
        c=sum(row[k]>0 for row in rows)
        v=dict(positions=j,starts=c,rate=c/n,ci=wilson(c,n))
        if not k.startswith('board_'): v['actions']=m
        summary[k]=v
    sample=np.random.default_rng(313106).integers(n,size=(10000,n))
    i,_,c,l,b=np.array(times).T
    def ratio(x,y):
        a,d=[np.bincount(i,weights=v,minlength=n)[sample].sum(1)for v in [x,y]]
        assert min(d)>0
        return dict(ratio=float(x.sum()/y.sum()),ci=np.quantile(a/d,[.025,.975]).tolist())
    def cost(x):
        return dict(sum_us=int(x.sum()),q_us=np.quantile(x,[.5,.95,.99,1]).tolist(),
            over_250ms=int(sum(x>250000)))
    clocks=dict(compile=cost(c),loss=cost(l),direct=cost(b),all_loss=cost(c+l),all_direct=cost(c+b),
          reduction_ratio=ratio(b,l),full_ratio=ratio(c+b,c+l))
    base=dict(mean=sum(score)/n,best=min(score),failed=score.count(241),zero=1-.05**(1/n),
          hits={k:sum(v<=k for v in score)for k in [156,159,165,170,175]})
    rep=dict(starts=n,baseline=base,queries=len(obs),primary=summary['S_loss'],summary=summary,clocks=clocks)
    (dest/'report.json').write_text(json.dumps(rep,indent=1)+'\n')
    print(base,len(obs),rep['primary'],clocks['full_ratio'])

analyze(*map(Path,sys.argv[1:]))
