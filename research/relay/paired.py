"""First proposals (including vetoes) and first accepted changes on the control path."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import subprocess
from concurrent.futures import ThreadPoolExecutor
import time
from zipfile import ZipFile

import numpy as np

from draw import N, HERE, name
from evaluate import base


def decode(blob):
    return list(map(json.loads,gzip.decompress(blob).splitlines()))


def trial(wide):
    *turns,end = wide
    return dict(seed=end['seed'],control=[t['decision']['inputs'] for t in turns[:min(end['pieces'],141)]])


def collect(folder, host, raw, workers):
    seeds = json.loads((folder/'draw.json').read_bytes())['seeds']
    if raw:
        assert (raw/'draw.json').read_bytes()==(folder/'draw.json').read_bytes()
    def one(i):
        f=name(i,'wide')
        if raw:
            while not (raw/f).is_file():
                time.sleep(2)
            blob=(raw/f).read_bytes()
        else:
            with ZipFile(folder/'games.zip') as z:
                blob=z.read(f)
        job=trial(decode(blob))
        assert job['seed']==seeds[i]
        output=subprocess.check_output([host],input=json.dumps(job).encode()+b'\n')
        assert len(output.splitlines())==1
        return output
    with ThreadPoolExecutor(workers) as p:
        data=[]
        for i,row in enumerate(p.map(one,range(N))):
            data.append(row)
            if (i+1)%12==0:
                print('audited openings',i+1,flush=True)
    (folder/'pairs.jsonl.gz').write_bytes(gzip.compress(b''.join(data),mtime=0))


def digs(game,t):
    if t<game[-1]['pieces']:
        return 100-game[t]['observation']['remaining']
    return game[-1]['cleared']


def records(i,games,groups):
    wide,relay=games
    assert len(groups)<=2
    t0=next((j for j,(a,b) in enumerate(zip(wide[:-1],relay[:-1]))
             if a['decision']!=b['decision']),None)
    assert [v['locked'] for v in groups if v['log'][0]==2]==(
        [t0] if t0 is not None and t0<=140 else [])
    if len(groups)==2:
        assert groups[0]['log'][0]==3 and groups[1]['log'][0]==2
        assert groups[0]['locked']<groups[1]['locked']
    for j,fork in enumerate(groups):
        t=fork['locked']
        assert 0<=t<=140 and (t0 is None or t<=t0)
        obs=wide[t]['observation']
        path=fork['path']
        assert path[0][0]==obs==relay[t]['observation']
        assert all(m['upper_161']>=m['observation']['remaining'] for m in wide[:t+1])
        assert path[0][1]!=wide[t]['decision']['inputs']
        status,n,w,g1,d1,g2,d2,rank=fork['log']
        assert status in (2,3) and 1<=rank<n<=3 and 6<=w<=10
        assert g1>0 and d1>=0 and (status==2)==(g2>0 or (g2==0 and d2>=0))
        assert (status==2)==(path[0][1]==relay[t]['decision']['inputs'])
        assert 0<len(path)<=21
        for k,(snapshot,keys,left) in enumerate(path):
            assert snapshot['locked']==t+k and len(snapshot['next'])==5
            assert keys[-1]=='HD' and snapshot['remaining']-left in (0,1)
            if k>0:
                assert snapshot['remaining']==path[k-1][2]
        d=digs(wide,t)
        yield dict(i=i,t=t,first=int(j==0),accepted=int(status==2),candidates=n,worlds=w,rank=rank+1,
                   hits1=g1,digs1=d1,hits2=g2,digs2=d2,short=int(len(path)<21),topout=int(fork['topout']),
                   wide=digs(wide,t+21)-d,forced=obs['remaining']-path[-1][2],
                   repeated=digs(relay,t+21)-d if status==2 else None)


def compare(group,field):
    if not group:
        return dict(n=0)
    assert len({r['i'] for r in group})==len(group)
    x,y = (np.array([r[k] for r in group]) for k in (field,'wide'))
    hits=(x>=13).astype(int)-(y>=13)
    results = dict(n=len(group),rank3=sum(r['rank']==3 for r in group),
                   short=sum(r['short'] for r in group),topout=sum(r['topout'] for r in group),
                   mean_wide=float(y.mean()),mean_alt=float(x.mean()),
                   digs=base.delta(x,y),ge13=base.paired_hit(x>=13,y>=13),
                   ci95_ge13=base.delta(hits,np.zeros_like(x))['ci95'])
    for j in [1,2]:
        results[f'forecast{j}']=float(np.mean([r[f'hits{j}']/r['worlds'] for r in group]))
    return results


def analyze(folder):
    data=decode((folder/'pairs.jsonl.gz').read_bytes())
    assert len(data)==N
    rows=[]
    with ZipFile(folder/'games.zip') as z:
        for i,forks in enumerate(data):
            games=[decode(z.read(name(i,a))) for a in ('wide','relay')]
            rows.extend(records(i,games,forks))
    subprocess.run(['node',HERE/'check_pairs.mjs',folder/'pairs.jsonl.gz'],check=True)
    if rows:
        base.report.save_csv(folder/'forks.csv',rows)
    proposals=[r for r in rows if r['first']]
    accepted=[r for r in rows if r['accepted']]
    result=dict(first=compare(proposals,'forced'),
                vetoed_first=compare([r for r in proposals if not r['accepted']],'forced'),
                approved_first=compare([r for r in proposals if r['accepted']],'forced'),
                changed=compare(accepted,'forced'),repeated=compare(accepted,'repeated'))
    (folder/'effect.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for key,row in result.items():
        print(key,row['n'],row.get('ge13'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--host',type=Path)
    parser.add_argument('--raw',type=Path)
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    if args.host:
        collect(args.folder,args.host,args.raw,args.workers)
    if not args.raw:
        analyze(args.folder)
