"""Full-game observations, public stopping decisions and finite clocks."""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from scipy.stats import binomtest
from draw import HERE,N,name
from check import base
from sub160.score import stop
from audit_bounded_independent import supply_ref
from reserve import NEON,PPS,renewal,reserve,tables,steps

TARGETS=((159,100),(159,90),(175,100))
SCENARIOS=((180,4,False),(150,4,False),(180,3,False),(180,6,False),(180,4,True))
FEE=10


def load(folder):
    m=json.loads((folder/'draw.json').read_bytes())
    assert len(set(m['seeds']))==N
    assert json.loads((folder/'physics.json').read_bytes())['games_sha256']==sha256((folder/'games.zip').read_bytes()).hexdigest()
    with ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(m['seeds']):
            f=name(i,'wide')
            g,end,_=base.pack.split(z.read(f),seed,'wide')
            notes=json.loads(gzip.decompress(z.read('path-'+f)))
            assert len(g)==len(notes)
            yield g,end,notes


def game(g,end):
    turns=[]
    for row in g:
        d=row['decision']
        turns.append(dict(obs=row['observation'],ms=0,
            play=[d[k] for k in ('piece','row','column','rotation')],swap=d['inputs'][0]=='Hold'))
    return dict(group='sim-wide',startup=0,end=end['pieces'],turns=turns)


def run_combo(folder,binary):
    with TemporaryDirectory() as tmp:
        jobs=Path(tmp)/'games'
        with jobs.open('w') as f:
            for g,end,_ in load(folder):
                assert end['status']=='finish'
                f.write(json.dumps(game(g,end))+'\n')
        raw=subprocess.check_output([binary,jobs,'159,175,finish','combo','2','8192','14'])
        out=folder/'proof.csv'
        if out.exists():
            def stable(data):
                return [{k:v for k,v in d.items() if k not in ('us','peak_us')}
                        for d in csv.DictReader(data.decode().splitlines())]
            assert stable(out.read_bytes())==stable(raw)
        else:
            out.write_bytes(raw)


def proxy_stop(g):
    for t,r in enumerate(g[:159]):
        o=r['observation']
        d=100-o['remaining']
        if d+supply_ref(159-t,o['hold'],[o['current'],*o['next']],r['mask'])<90:
            return t
    return min(159,len(g))


def records(folder):
    with (folder/'proof.csv').open() as f:
        proofs=list(csv.DictReader(f))
    assert len(proofs)==3*N
    cpu=json.loads((folder/'cpu.json').read_bytes())
    out=[]
    for i,(g,end,notes) in enumerate(load(folder)):
        a,b,v=proofs[3*i:3*i+3]
        assert all(int(row['id'])==i and row['mode']=='Combo' for row in (a,b,v))
        assert [int(r['target']) for r in (a,b,v)]==[159,175,len(g)]
        assert int(v['new'])==int(v['base'])==len(g)
        assert int(a['base'])==stop(g)
        assert end['status']=='finish' and len(g)==end['pieces']
        d=[100-r['observation']['remaining'] for r in g]+[100]
        assert np.all(np.isin(np.diff(d),[0,1]))
        guard=next((t for t,n in enumerate(notes) if isinstance(n,dict) or 3+60.1*n[2]>=350),len(g))
        costs=[1/PPS+max(0,base.SCALE*(r['wall_us']+n[5])/1000+15-100)/1000
               for r,n in zip(g,notes) if not isinstance(n,dict)]
        assert len(costs)==len(g)
        rec=dict(i=i,seed=end['seed'],pieces=len(g),d159=d[min(159,len(g))],
                 base=int(a['base']),combo=int(a['new']),saved=int(a['base'])-int(a['new']),
                 combo_ms=float(a['us'])/1000,base175=int(b['base']),combo175=int(b['new']),
                 proxy=proxy_stop(g),guard=guard,cpu_s=cpu[name(i,'wide')])
        assert rec['saved']>=0 and rec['combo175']<=rec['base175']
        out.append(dict(r=rec,d=d,cost=costs))
    base.report.save_csv(folder/'paired.csv',[x['r'] for x in out])
    return out


def stats(data):
    rng=np.random.default_rng(317)
    boot=rng.integers(N,size=(10000,N))
    def est(x):
        return dict(mean=float(x.mean()),ci95=np.quantile(x[boot].mean(1),[.025,.975]).tolist())
    def vals(k):
        return np.array([x['r'][k] for x in data])
    n=vals('pieces')
    digs=vals('d159')
    blocks=np.diff(np.array([g['d'][:157:6] for g in data]),axis=1)
    old,new=vals('base'),vals('combo')
    report=dict(n=N,mean=n.mean(),best=int(n.min()),median=float(np.median(n)),cpu_s=vals('cpu_s').mean(),
               hits={str(k):int((n<=k).sum()) for k in (159,165,167,170,175)},
               upper159=base.upper(N,int((n<=159).sum())),d159=digs.mean(),sd159=digs.std(ddof=1),
               ge90=int((digs>=90).sum()),ge94=int((digs>=94).sum()),max159=int(digs.max()),
               base=old.mean(),combo=new.mean(),earlier=int((old>new).sum()),gain=est(old-new),
               combo_ms=est(vals('combo_ms')),net_s=est((old-new)/PPS-vals('combo_ms')/1000),
               six=dict(count=np.bincount(blocks.flatten(),minlength=7).tolist(),var=blocks.var(ddof=1),
                   adjacent=float(np.corrcoef(blocks[:,:-1].flatten(),blocks[:,1:].flatten())[0,1]),
                   var156_per_block=blocks.sum(1).var(ddof=1)/26))
    return report


def handle(policy,table,t,d,left,unused,goal,target):
    if policy=='reserve':
        return reserve(table,t,d,left,unused)
    if policy=='guarded' and (unused==0 or steps(left)<steps(FEE)+target):
        return False
    return policy in ('renewal','guarded') and renewal(t,d,NEON[goal])


def path(g,policy,target,goal,table,left,unused,loaded):
    r=g['r']
    if goal==90:
        proof=r['proxy']
    else:
        proof=r[('base' if policy=='base' else 'combo')+('175' if target==175 else '')]
    end=min(target,r['pieces'])
    assert proof<=end
    for t in range(end+1):
        d=g['d'][t]
        if d>=goal:
            return t,'hit',left
        if t>=proof:
            return t,'proof' if t<end else 'limit',left
        if handle(policy,table,t,d,left,unused,goal,target):
            return t,'soft',left
        cost=g['cost'][t] if loaded else 1/PPS
        if left+1e-8<cost:
            return t,'time',0.
        if r['guard']==t:
            return t,'guard',max(0,left-cost)
        left=max(0,left-cost)
    raise AssertionError


def session(data,detail,policy,target,goal,seconds,cap,loaded):
    tab=tables(target,goal,seconds,cap,FEE) if policy=='reserve' else None
    trace=[]
    duration=[]
    events=[]
    for block in range(0,len(data),cap):
        left=float(seconds)
        hit=False
        for j,g in enumerate(data[block:block+cap]):
            if left+1e-8<FEE+100/PPS:
                break
            left-=FEE
            end=min(target,g['r']['pieces'])
            room=sum(g['cost'][:end]) if loaded else end/PPS
            before=left
            t,result,left=path(g,policy,target,goal,tab,left,cap-j-1,loaded)
            true=int(g['d'][end]>=goal)
            hit=result=='hit'
            assert not hit or true
            trace.append(dict(target=target,goal=goal,seconds=seconds,cap=cap,loaded=int(loaded),
                       policy=policy,session=block//cap,i=g['r']['i'],start=j+1,full=int(room<=before+1e-8),
                       locks=t,digs=g['d'][t],reason=result,hit=int(hit),would_hit=true,
                       budget_s=round(before,6),left_s=round(left,6)))
            if hit or result in ('guard','time'):
                break
        events.append(int(hit))
        duration.append(seconds-left)
    detail.extend(trace)
    n=len(events)
    s=sum(events)
    return dict(windows=n,starts=len(trace),slots=sum(x['full'] for x in trace),
                hits=s,upper95=base.upper(n,s),elapsed_s=float(np.mean(duration)),
                ends=dict(Counter(x['reason'] for x in trace)),
                soft_losses=sum(r['would_hit'] for r in trace if r['reason']=='soft'),
                soft_last=sum(r['reason']=='soft' and r['start']==cap for r in trace),
                soft_no_room=sum(r['reason']=='soft' and r['left_s']+1e-6<FEE+target/PPS for r in trace)),np.array(events)


def compare(data,folder):
    summary=stats(data)
    detail=[]
    ss={}
    for target,goal in TARGETS:
        for seconds,cap,loaded in SCENARIOS:
            k=f'{target}-{goal}-{seconds}-{cap}-{int(loaded)}'
            ss[k]={}
            for pol in ['base','combo','reserve']+(['renewal','guarded'] if target==159 else []):
                result,h=session(data,detail,pol,target,goal,seconds,cap,loaded)
                if pol=='combo':
                    ref=h
                if pol not in ('base','combo'):
                    x,y=int((h>ref).sum()),int((h<ref).sum())
                    result['versus_combo']=dict(added=x,lost=y,p=binomtest(x,x+y).pvalue if x+y else 1.)
                ss[k][pol]=result
    summary['sessions']=ss
    base.report.save_csv(folder/'sessions.csv',detail)
    (folder/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print({k:v for k,v in summary.items() if k!='sessions'})
    print(ss['159-100-180-4-0'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--combo',type=Path)
    a=p.parse_args()
    if a.combo:
        run_combo(a.folder,a.combo)
    compare(records(a.folder),a.folder)
