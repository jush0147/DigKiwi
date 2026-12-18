"""Post-freeze sensitivity to the Windows challenge controller. No game reruns."""
import argparse
import csv
import gzip
from hashlib import sha1, sha256
import json
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def calibration(folder):
    raw = (HERE/'challenge-benchmark.json').read_bytes()
    blob = sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    assert blob == '24ad09c8096fcff7da4b32e497799cf5c2ef5f06'
    bench = json.loads(raw)
    trace = (ROOT/'research/neon_baseline/results/15818451016100473251.jsonl.gz').read_bytes()
    assert sha256(trace).hexdigest()==bench['sha256']['reference']
    ref = list(map(json.loads,gzip.decompress(trace).splitlines()))[1:-1]
    requests = (ROOT/'deploy/evidence/flux-2pps.jsonl').read_bytes().splitlines()
    obs = [e['observation'] for e in map(json.loads,requests) if e['event']=='request']
    assert len(obs)==len(ref)==159
    for r,o in zip(ref,obs,strict=True):
        assert o==dict(current=r['cur'],next=r['q'],hold=r['hold'],locked=r['turn'],
                       rows=r['rows'],remaining=r['remaining'],garbage_rows=r['g'])
    win = np.array(bench['latency_ms']['pivot']['raw'])
    rpc = json.loads((folder/'fixtures.json').read_bytes())['raw_ms']['flux-2pps']
    base = np.array(rpc['pivot'])
    assert len(win)==len(base)==len(rpc['reach'])==len(obs)
    rates = {r['strategy']:r['pps'] for r in bench['throughput']}
    def quant(v):
        return [float(sorted(v)[math.ceil(len(v)*p)-1]) for p in (.5,.95,.99,1)]
    # Scale by the matched Pivot median. Use per-board ratios as a cross-check.
    scale = float(np.median(win/base))
    report = dict(n=len(obs),pps=rates,scale=scale,correlation=float(np.corrcoef(win,base)[0,1]),
                  ratios=quant(win/base),pivot_ms=quant(win),
                  reach_estimated_ms=quant(np.array(rpc['reach'])*scale),
                  reach_paired_estimated_ms=quant(np.array(rpc['reach'])*win/base))
    return report


def games(folder,arm):
    with (folder/'paired.csv').open() as f, ZipFile(folder/'games.zip') as z:
        for r in csv.DictReader(f):
            if r['arm']!=arm:
                continue
            i=int(r['i'])
            filename=f'{i:03}-{arm}.jsonl.gz'
            turns=list(map(json.loads,gzip.decompress(z.read(filename)).splitlines()))[:-1]
            notes=json.loads(gzip.decompress(z.read('path-'+filename)))
            assert i>=0 and len(turns)==len(notes)==int(r['locks175'])
            assert all(isinstance(p,list) for p in notes)
            times=np.array([(m['wall_us']+p[5])/1000 for m,p in zip(turns,notes,strict=True)])
            unsafe=next((j for j,p in enumerate(notes) if 3+60.1*p[2]>=350),len(notes))
            yield i,times,unsafe,r


def simulate(data,scale,pps,budget,hit):
    # Model overlap. Only charge compute above the assumed in-slot allowance.
    # This is a sensitivity calculation, not a physical input deadline.
    assert 0<pps<=4
    prefix=[]
    elapsed=[]
    full=[]
    for i,times,unsafe,r in data:
        assert i==len(elapsed)
        n=int(r['gate']) if hit=='finish161' else 161 if hit=='progress90' else len(times)
        assert n<=len(times)
        proof=hit=='finish161'
        compute=times*scale+15*proof
        prefix.extend(compute[:n])
        cost=1000/pps+np.maximum(0,compute-budget)
        full.append(float(cost[:161].sum()/1000))
        duration=10000+cost[:n].sum()+15*(proof and n<161)
        event={'progress90':int(r['digs'])>=90,'finish175':bool(int(r['finish175'])),
               'finish161':bool(int(r['hit']))}[hit]
        elapsed.append((duration,event,unsafe<n))
    report=dict(n=len(prefix),over=int(np.sum(np.array(prefix)>budget)),
                mean_to_161=float(np.mean(full)),mean_start=float(np.mean([v[0] for v in elapsed])/1000))
    for cap in (2,3):
        hits=starts=late=aborts=0
        assert len(data)%cap==0
        for k in range(0,len(data),cap):
            ms=180000
            for duration,event,abort in elapsed[k:k+cap]:
                if ms<10000+100*1000/pps:
                    break
                starts+=1
                ms-=duration
                if ms<0:
                    late+=1
                    break
                if abort:
                    aborts+=1
                    break
                if event:
                    hits+=1
                    break
        report[str(cap)]=dict(sessions=len(data)//cap,hits=hits,starts=starts,timeouts=late,aborts=aborts)
    return report


def run(folder):
    bench=calibration(folder)
    report=dict(calibration=bench)
    cases=[('main',3.68,100,bench['scale']),('prefix',bench['pps']['pivot'],100,bench['scale']),
           ('tight',3.68,65,bench['scale']),('slow',3.68,65,2.25)]
    for arm in ('pivot','reach'):
        data=list(games(folder,arm))
        report[arm]={}
        for name,pps,budget,scale in cases:
            scenario=dict(pps=pps,allowance=budget,scale=scale)
            for goal in ('finish161','progress90','finish175'):
                scenario[goal]=simulate(data,scale,pps,budget,goal)
            report[arm][name]=scenario
    (folder/'cadence.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    run(**vars(parser.parse_args()))
