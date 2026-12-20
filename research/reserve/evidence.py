"""Independent reconstruction of the renewal comparison and tail sensitivity."""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import numpy as np
from scipy.stats import binomtest
from model import OLD,HERE
from reserve import LAWS,NEON,PPS,blocks,law,renewal,tables

FP='c21080becca86f05332d66d6f4574071e1b45ef2:research/first_principles/'
REF='2aacb7658b2fa00a87fa2a012fbad7f2eb87c980:research/convert_paired_eval/results/games_15000.csv.gz'


def blob(path):
    return subprocess.check_output(['git','show',path])


def csv_rows(path):
    return list(csv.DictReader(blob(FP+path).decode().splitlines()))


def paired(x,y):
    v=np.array(y)-np.array(x)
    idx=np.random.default_rng(121).integers(len(v),size=(10000,len(v)))
    a,b=int((v<0).sum()),int((v>0).sum())
    return dict(n=len(v),first=float(np.mean(x)),second=float(np.mean(y)),delta=float(v.mean()),
                ci95=np.quantile(v[idx].mean(1),[.025,.975]).tolist(),
                negative=a,positive=b,tied=len(v)-a-b,sign_p=binomtest(a,a+b).pvalue if a+b else 1.)


def cuts(d,setup,goal):
    b=list(NEON[goal])
    if setup==2:
        b[0]+=1
        if goal==90:
            b[1]+=1
    if setup==5 and goal==90:
        b[0]+=1
    return next((t for t in range(18,145,18) if renewal(t,d[t],b)),159)


def progress(rows,goal,setup):
    d=np.array([x[159] for x in rows])
    e=np.array([cuts(x,setup,goal) for x in rows])
    success=d>=goal
    saved=(e==159)&success
    time=e/PPS+setup
    full=159/PPS+setup
    out=dict(n=len(rows),total=int(success.sum()),retained=int(saved.sum()),
        locks=float(e.mean()),duration=float(time.mean()),actually_measured_gain=None)
    if success.any():
        idx=np.random.default_rng(603).integers(len(e),size=(10000,len(e)))
        denom=success[idx].sum(1)
        mask=denom>0
        ratio=full*saved[idx].sum(1)[mask]/(time[idx].mean(1)[mask]*denom[mask])
        out['actually_measured_gain']=float(full*saved.sum()/(success.sum()*time.mean()))
        out['gain_ci']=np.quantile(ratio,[.025,.975]).tolist()
    return out


def historical():
    rows=[]
    tags=dict(OLD,scout='wide',prism='wide',strata='wide')
    seeds=set()
    for label,arm in tags.items():
        p=HERE.parent/label/'results'
        with ZipFile(p/'games.zip') as z:
            for i,seed in enumerate(json.loads((p/'draw.json').read_bytes())['seeds']):
                *turns,end=map(json.loads,gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines())
                assert seed not in seeds and seed==end['seed'] and end['status']=='finish'
                seeds.add(seed)
                rows.append([100-r['observation']['remaining'] for r in turns[:159]]+[100-turns[159]['observation']['remaining']])
    assert len(rows)==600
    return rows


def forward(kind,period=18,goal=100):
    # Forward probabilities use the 159 deadline and the frozen renewal table.
    q=np.array([1.])
    elapsed=0.
    t=0
    kept=[]
    for n in blocks(159):
        if period and t%period==0 and t and t<=144:
            q[:NEON[goal][t//18-1]]=0.
        elapsed+=q.sum()*n
        q=np.convolve(q,law(n,kind))
        t+=n
        kept.append(float(q.sum()))
    return dict(hit=float(q[goal:].sum()),duration=float(elapsed/PPS+10),survive=kept[-1])


def audit(folder,play):
    ref=blob(REF)
    assert sha256(ref).hexdigest()=='7be75921311c4788adde551ece59c4b4519edca5c5f192520921ed0c1649940d'
    calib=[int(r['digs_at_161']) for r in csv.DictReader(gzip.decompress(ref).decode().splitlines()) if r['strategy']=='wide_v2']
    assert len(calib)==5000
    wide=csv_rows('blind/wide_v2_blind256.csv')
    pace=csv_rows('blind/pace_v2_blindA.csv')+csv_rows('blind/pace_v2_blindB.csv')
    seeds=blob(FP+'blind/blind_256.txt').decode().splitlines()
    assert [r['seed'] for r in wide]==[r['seed'] for r in pace]==seeds and len(set(seeds))==256
    assert all(r['topout']==r['fallbacks']=='0' for r in wide+pace)
    data=dict(calibration=dict(n=len(calib),rate=np.mean(calib)/161,var=np.var(calib,ddof=1)/161))
    for name,fn in [('pieces',lambda r:int(r['pieces'])),('d159',lambda r:int(r['digs_159'])),
           ('le175',lambda r:int(int(r['pieces'])<=175)),('ge90',lambda r:int(int(r['digs_159'])>=90))]:
        data[name]=paired(list(map(fn,wide)),list(map(fn,pace)))
    dev=csv_rows('dev/wide_v2_64.csv')
    trials=['strat_w14_64','pace_v2_64','expectimax_k3_64','fast_v2_64']+[f'cramer_t{v}' for v in ['0.5','1.0','1.5','2.2']]
    data['dev']={}
    for key in trials:
        rows=csv_rows(f'dev/{key}.csv')
        assert [r['seed'] for r in dev]==[r['seed'] for r in rows]
        data['dev'][key]=paired([int(r['pieces']) for r in dev],[int(r['pieces']) for r in rows])
    old=historical()
    x=np.diff(np.array(old)[:,:157:6],axis=1)
    data['six']=dict(count=np.bincount(x.flatten(),minlength=7).tolist(),
                     variance=x.var(ddof=1),var156_per_block=x.sum(1).var(ddof=1)/26,
                     lag1=np.corrcoef(x[:,:-1].flatten(),x[:,1:].flatten())[0,1])
    data['renewal']={}
    for name,rows in [('neon_wide',wide),('neon_pace',pace),('archive',old)]:
        d=rows if name=='archive' else [{**{t:int(r[f'd{t}']) for t in range(18,145,18)},
                                      159:int(r['digs_159'])} for r in rows]
        data['renewal'][name]={str(goal):[progress(d,goal,s) for s in (2,5,10)] for goal in (90,100)}
    laws={}
    for kind,table in zip(LAWS,tables(159,100,180,4,10)):
        u=forward(kind,0)
        v=forward(kind)
        assert np.isclose(table.values[0],u['hit'],atol=1e-16,rtol=1e-8)
        laws[kind]=dict(p=law(6,kind).tolist(),single=u['hit'],renewal=v,
                 retention=v['hit']/u['hit'],finite_model_values=table.values)
    data['laws']=laws
    if play:
        raw=subprocess.check_output([play,'--strategy','flux','--uniform','--seed','15818451016100473251','--trace'])
        *moves,end=map(json.loads,raw.splitlines())
        assert end['status']=='finish' and end['pieces']==159
        items=[100-r['observation']['remaining'] for r in moves]+[100]
        data['flux']=dict(digs=items,renewal159=cuts(items,10,100))
        (folder/'flux.json').write_text(json.dumps(data.pop('flux'),indent=2)+'\n')
    (folder/'audit.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print(data['pieces'],data['six'],laws)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--play',type=Path)
    audit(**vars(p.parse_args()))
