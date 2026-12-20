"""Crossed conditional effects. Each bootstrap unit is an opening, never a cell."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np
from noise import weights,interval,ratio

ARMS=('scout','prism')


def decompose(w,x):
    # Rows have the same piece stream, columns the same hole stream.
    x=np.asarray(x,float)
    a,b,c,d=x.T
    diagonal=(a*d+b*c)/2
    mu=w@x.mean(axis=1)
    raw=w@diagonal
    signal=raw-mu**2
    pieces=w@((a*b+c*d)/2-diagonal)
    holes=w@((a*c+b*d)/2-diagonal)
    interaction=w@((a-b-c+d)**2/4)
    noise=pieces+holes+interaction
    assert np.allclose(noise,w@((a-d)**2+(b-c)**2)/4)
    assert np.allclose(noise+signal,w@(x*x).mean(axis=1)-mu**2)
    return {k:interval(v) for k,v in dict(mean=mu,between=signal,pieces=pieces,holes=holes,
            interaction=interaction,within=noise,repeatability=ratio(signal,signal+noise),
            replace_pieces=pieces+interaction,replace_holes=holes+interaction,
            piece_minus_hole=pieces-holes).items()}


def summary(w,a,b,m):
    d=b-a
    merged=m>0
    assert (d[merged]==0).all()
    def hist(f):
        return np.bincount(f.sum(axis=1),minlength=5).tolist()
    out=dict(positions=len(a),cells=d.size,merged=int(merged.sum()),merged7=int(((m>0)&(m<=7)).sum()),
             won=int((d>0).sum()),lost=int((d<0).sum()),flat=int((d==0).sum()),
             merged_per_fork=hist(merged),won_per_fork=hist(d>0),lost_per_fork=hist(d<0),
             both_signs=int(((d.max(axis=1)>0)&(d.min(axis=1)<0)).sum()),
             best_case=interval(w@d.clip(min=0).mean(axis=1)),
             digs=decompose(w,d),abs_digs=decompose(w,abs(d)),merger=decompose(w,merged))
    for k in (12,13):
        rise=(a<k)&(b>=k)
        drop=(b<k)&(a>=k)
        out[f'ge{k}']=dict(added=int(rise.sum()),lost=int(drop.sum()),
           net=interval(w@(rise.astype(int)-drop).mean(axis=1)))
    return out


def load(folder):
    with (folder/'grid.csv').open() as f:
        data=list(csv.DictReader(f))
    scores={}
    tables={}
    for arm in ARMS:
        with (folder/f'{arm}-interventions.csv').open() as f:
            cases={int(r['i']):r for r in csv.DictReader(f)}
        rows=[r for r in data if r['arm']==arm]
        ids=[int(r['i']) for r in rows[::4]]
        assert sorted(cases)==ids and len(rows)==4*len(ids)
        for j,r in enumerate(rows):
            i=ids[j//4]
            assert int(r['i'])==i and r['locked']==cases[i]['locked']
            assert (int(r['pieces']),int(r['holes']))==divmod(j%4,2)
        def get(field):
            return np.array([int(r[field]) for r in rows]).reshape(-1,4)
        a,b,m=map(get,['wide','single','merged'])
        w=weights(ids)/len(ids)
        out=summary(w,a,b,m)
        out['rank']=dict(sorted(Counter(r['rank'] for r in rows[::4]).items()))
        # Exploratory replication of the old high/low split within Scout alone.
        # Not every Scout input appears in Wide's top six.
        def bucket(r):
            return 'unknown' if r['shared'] in ('','-1') else 'high' if int(r['shared'])>=600 else 'low'
        groups=np.array([bucket(r) for r in rows[::4]])
        out['overlap']={}
        for label in ('high','low','unknown'):
            mask=groups==label
            if mask.any():
                n=int(mask.sum())
                out['overlap'][label]=summary(weights(range(n))/n,a[mask],b[mask],m[mask])
        metrics={}
        for j,i in enumerate(ids):
            r=cases[i]
            t=int(r['reunion'] or 0)
            x,y=int(r['wide20']),int(r['single20'])
            metrics[i]=dict(first_lock=int(r['locked']),merged7=int(0<t<=7),merged20=int(0<t<=20),
                merged42=int(0<t<=42),abs20=abs(y-x),digs20=y-x,
                grid_merged7=((m[j]>0)&(m[j]<=7)).mean(),grid_merged20=(m[j]>0).mean(),
                grid_abs20=abs(b[j]-a[j]).mean(),grid_digs20=(b[j]-a[j]).mean(),
                grid_change20=(a[j]!=b[j]).mean(),
                grid_ge12=((b[j]>=12).astype(int)-(a[j]>=12)).mean())
        tables[arm]=metrics
        for label,condition in [('won',1),('lost',-1),('flat',0)]:
            mask=np.array([np.sign(metrics[i]['digs20'])==condition for i in ids])
            x=(b-a)[mask]
            out['original_'+label]=dict(n=int(mask.sum()),won=int((x>0).sum()),lost=int((x<0).sum()),
                                            flat=int((x==0).sum()))
        scores[arm]=out
    common=sorted(tables['scout'].keys()&tables['prism'].keys())
    w=weights(common)/len(common)
    paired=dict(n=len(common))
    for field in tables['prism'][common[0]]:
        x,y=[np.array([tables[arm][i][field] for i in common]) for arm in ('prism','scout')]
        paired[field]=dict(interval(w@(x-y)),prism=float(x.mean()),scout=float(y.mean()),
            low=int((x<y).sum()),equal=int((x==y).sum()),high=int((x>y).sum()))
    scores['prism_minus_scout']=paired
    return scores


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    path=p.parse_args().folder
    results=load(path)
    (path/'crossed.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    for arm in ARMS:
        r=results[arm]
        print(arm,r['cells'],r['merged'],r['won'],r['lost'],r['flat'])
        print({k:round(v['value'],5) for k,v in r['digs'].items()})
