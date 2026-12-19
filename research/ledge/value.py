"""Cross old/refit score trees with historical features and fixed action pairs."""
import argparse
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'reach'
FITS={'old':OLD,'refit':HERE/'development/refit'}
sys.path.append(str(OLD))
from probe import calls,save
from audit import public_next


def predict(x,model):
    vals=iter(map(int,model.read_text().split()))
    pred=np.full(len(x),next(vals),dtype=np.int64)
    # Apply the exact integer thresholds and the exported leaf increments.
    for _ in range(180):
        tree=np.array([[next(vals) for _ in range(4)] for _ in range(next(vals))])
        def visit(i,ix):
            k,t,left,right=tree[i]
            if k<0:
                pred[ix]+=t
                return
            mask=x[ix,k]<=t
            visit(left,ix[mask])
            visit(right,ix[~mask])
        visit(0,np.arange(len(x)))
    assert next(vals,None) is None
    return np.trunc(pred/1000).astype(int)


def scores(x,folder):
    return np.stack([predict(x,folder/f'{n}.txt') for n in ('mean','moment')],axis=1)


def observations(old,new):
    report={}
    for label in ['tail_value','pivotal','cpu_slack']:
        x,y=[np.load(t/f'{label}.npy') for t in (old,new)]
        for data,f in zip((x,y),FITS.values()):
            assert sha256(data.tobytes()).hexdigest()==json.loads((f/'training.json').read_bytes())[label]['digest']
        # Both exports preserve source order. An unambiguous deletion-only
        # alignment must match in both directions on the label and 50 fields
        # unaffected by the landing kernel.
        def align(a,b):
            j=0
            keep=[]
            for i,row in enumerate(a):
                if j<len(b) and np.array_equal(row[:51],b[j,:51]):
                    j+=1
                    keep.append(i)
            assert j==len(b)
            return np.array(keep)
        keep=align(x,y)
        assert np.array_equal(keep,len(x)-1-align(x[::-1],y[::-1])[::-1])
        x=x[keep]
        changes=(x!=y).any(1)
        r=dict(shared=len(y),dropped=int(len(np.load(old/f'{label}.npy',mmap_mode='r'))-len(y)),
               changed=int(changes.sum()),changed_final_cost=int(sum(x[:,121]!=y[:,121])),
               first_layer_peak=int(sum(x[:,53]!=y[:,53])))
        report[label]=r
        if label!='cpu_slack':
            continue
        z=x[:,0]
        r['combinations']={}
        for version,data in [('v0',x),('v2',y)]:
            for model,folder in FITS.items():
                avg=scores(data[:,1:],folder).mean(1)/1000
                r['combinations'][version+'_'+model]=dict(auc9=float(roc_auc_score(z>=9,avg)),
                    auc10=float(roc_auc_score(z>=10,avg)),rmse=float(np.mean((avg-z)**2)**.5),
                    changed_auc9=float(roc_auc_score(z[changes]>=9,avg[changes])),
                    changed_rmse=float(np.mean((avg[changes]-z[changes])**2)**.5))
    return report


def actions(binaries,out):
    d=OLD/'results'
    with (d/'decisions.csv').open() as f:
        changes=[r for r in csv.DictReader(f) if r['changed']=='1']
    with (d/'synthetic.csv').open() as f:
        synth=list(csv.DictReader(f))
    jobs=map(json.loads,gzip.open(d/'jobs.jsonl.gz'))
    paths=map(json.loads,gzip.open(d/'consequences.jsonl.gz'))
    states=[]
    pairs=[]
    for r,s,job,branches in zip(changes,synth,jobs,paths,strict=True):
        if r['stage']!='7':
            continue
        assert (s['i'],s['t'])==(r['i'],r['t'])
        old=job['observed']
        slices=[]
        for branch in branches:
            after=branch['path'][0]['observation']
            start=len(states)
            states.extend(public_next(old,after))
            slices.append((slice(start,len(states)),old['remaining']-after['remaining']))
        pairs.append((r,s,slices))
    rows=[dict(i=r['i'],t=r['t'],synthetic15=float(s['mean15']),synthetic20=float(s['mean']),
               hurdle=(100+int(r['w3'])//2)/1000) for r,s,_ in pairs]
    summary={}
    for version,binary in zip(('v0','v2','ledge'),binaries,strict=True):
        features=calls(binary,states)
        assert all(v is not None for v in features)
        for model,folder in FITS.items():
            pred=scores(np.asarray(features),folder)
            key=f'{version}_{model}'
            kept=[]
            for row,(r,s,slices) in zip(rows,pairs,strict=True):
                a,b=[pred[sl].sum(0)//len(pred[sl])+1000*dig for sl,dig in slices]
                if key=='v0_old':
                    assert tuple(b-a)==(int(r['w1']),int(r['w2']))
                row[key]=int((b-a).sum()/2)/1000
                if row[key]>row['hurdle']:
                    kept.append(row)
            summary[key]=dict(retained=len(kept),
                at15=sum(t['synthetic15'] for t in kept)/len(rows),
                at20=sum(t['synthetic20'] for t in kept)/len(rows))
    save(rows,out/'fixed_pairs.csv')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('out','old','new'):
        parser.add_argument(key,type=Path)
    parser.add_argument('binaries',nargs=3,type=Path)
    args=parser.parse_args()
    stats=observations(args.old,args.new)
    stats['fixed_pairs']=actions(args.binaries,args.out)
    (args.out/'features.json').write_text(json.dumps(stats,indent=2,allow_nan=False)+'\n')
