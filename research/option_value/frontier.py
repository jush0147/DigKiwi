"""Post-hoc comparison of two ranking objectives on exactly the same menus."""
import csv,gzip,sys,json
from collections import defaultdict
from pathlib import Path
from itertools import combinations
from panel import recover,roots
from paired_stats import table

def check(material,chosen):
    by=defaultdict(list)
    for (a,b,c),bits in material.items():
        by[a,b].append((c,bits))
    fixed=max(x.bit_count() for x in material.values())
    front=[]
    for (a,b),group in sorted(by.items()):
        for (u,x),(v,y) in combinations(sorted(group),2):
            d=[(x>>j&3).bit_count()-(y>>j&3).bit_count() for j in range(0,24,2)]
            if not (1<=sum(h>0 for h in d)<=6 and 1<=sum(h<0 for h in d)<=6):continue
            pos=sum(max(h,0) for h in d)
            neg=sum(max(-h,0) for h in d)
            gain=min(pos,neg)
            base=max(x.bit_count(),y.bit_count())
            m=base+gain
            assert m<=24 and m==x.bit_count()+neg==y.bit_count()+pos
            front.append((gain,m,sum(h!=0 for h in d),a,b,u,v))
    h=max(front,key=lambda z:z[:3])
    assert h[3:]==tuple(chosen)
    top=max(front,key=lambda z:(z[1],z[0],z[2]))
    vals=roots(material)
    strict=max(v['S'] for v in vals.values())
    assert h[1]<=top[1]<=strict and strict>=fixed
    return dict(strict=strict,menus=len(front),fixed=fixed,local=h[1],gain=h[0],cost=fixed-(h[1]-h[0]),
                best=top[1],best_gain=top[0],best_plan=' '.join(top[3:]))

def describe(rows):
    return dict(cases=len(rows),strict=sum(r['strict'] for r in rows),
                strict_beats=sum(r['strict']>r['fixed'] for r in rows),
                fixed=sum(r['fixed'] for r in rows),
                acquired=sum(r['gain'] for r in rows),spent=sum(r['cost'] for r in rows),
                matched=sum(r['local'] for r in rows),best_match=sum(r['best'] for r in rows),
                best_beats=sum(r['best']>r['fixed'] for r in rows),
                local_beats=sum(r['local']>r['fixed'] for r in rows),
                local_ties=sum(r['local']==r['fixed'] for r in rows),
                suboptimal=sum(r['best']>r['local'] for r in rows),
                no_chance=sum(r['fixed']==24 for r in rows))

def main(src,dst,build):
    dev=src/'development'
    data=recover(dev/'masks.gz')
    prior=[]
    for r in csv.DictReader((dev/'cases.csv').open()):
        if r['used']!='1':continue
        i,t=int(r['i']),int(r['t'])
        mat={k:x for k,(x,y) in data[i,t].items()}
        prior.append(dict(i=i,t=t,**check(mat,[r[k] for k in ['a','b','A','B']])))
    public=src/'results'
    # Fresh sample archive is now diagnostic. Export full masks for each selected position.
    triggers={}
    for i in range(len(json.loads((public/'draw.json').read_bytes())['seeds'])):
        event=json.loads(gzip.decompress((public/f'{i:02}.json.gz').read_bytes()))
        if event['t'] is None:continue
        t=event['t']
        triggers[i,t]=(event['worlds'][0][1][0]['trace'][0][0],event['menu'])
    from panel import tables
    obs={k:x for k,(x,m) in triggers.items()}
    active=[]
    for ((i,t),(o,m)),masks in zip(triggers.items(),tables(obs,build/'table'),strict=True):
        assert all(x==y for x,y in masks.values())
        d=check({k:x for k,(x,y) in masks.items()},[*m['prefix'],*m['options']])
        assert d['local']==m['matched'] and d['fixed']==m['global_fixed']
        active.append(dict(i=i,t=t,**d))
    for name,group in [('historical',prior),('reused',active)]:
        table(dst/(name+'.csv'),group)
        print(name,describe(group))
    (dst/'frontier.json').write_text(json.dumps(dict(historical=describe(prior),reused=describe(active)),indent=2)+'\n')

if __name__=='__main__':main(*map(Path,sys.argv[1:]))
