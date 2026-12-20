"""Finite time sensitivity. A partial fourth start is not a full opportunity."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from draw import HERE,ARMS,N,name
from check import base
from sub160.score import stop
from scout.collect import rpc

# Synthetic stress scenarios. No claim of observing real gravity phases.
STRESS=[(g,p,spacing,delay) for g in (1000,500) for p in (.001,.5,.999)
        for spacing,delay in ((25,0),(60.1,0),(25,300))]
DELAYS=(0,50,100,150,300,600)
STEP=1000/3.7


def windows(games):
    spent=[]
    started=full=hit=0
    outcomes=Counter()
    locks=play_ms=0
    for j in range(0,N,4):
        left=180000.
        for proof,win,route,cost in games[j:j+4]:
            if left<10000+100*STEP:
                break
            left-=10000
            started+=1
            if len(cost)==159 and sum(cost)<=left:
                full+=1
            upto=proof if route<0 else min(proof,route)
            elapsed=sum(cost[:upto])
            if elapsed>left:
                outcomes['time']+=1
                left=0
                break
            left-=elapsed
            locks+=upto
            play_ms+=elapsed
            if upto<proof:
                outcomes['guard']+=1
                break
            if win:
                hit+=1
                outcomes['success']+=1
                break
            if proof<159:
                left=max(0.,left-15)
                outcomes['bound']+=1
            else:
                outcomes['limit']+=1
        spent.append((180000-left)/1000)
    return dict(windows=len(spent),starts=started,slots159=full,hits=hit,ends=dict(outcomes),
                elapsed_s=float(np.mean(spent)),active_pps=1000*locks/play_ms if play_ms else None)


def clock(folder):
    seeds=json.loads((folder/'draw.json').read_bytes())['seeds']
    summary=json.loads((folder/'summary.json').read_bytes())
    reference={}
    stress={}
    raw=[]
    with ZipFile(folder/'games.zip') as z,rpc(['node',HERE/'gravity.mjs']) as verify:
        for a in ARMS:
            regular={d:[] for d in DELAYS}
            sampled={s:[] for s in STRESS}
            errors={s:Counter() for s in STRESS}
            for i,seed in enumerate(seeds):
                f=name(i,a)
                moves,end,_=base.pack.split(z.read(f),seed,a)
                proof=stop(moves)
                win=end['status']=='finish' and end['pieces']<=159
                assert win or len(moves)>=159  # a short failure needs explicit accounting
                notes=json.loads(gzip.decompress(z.read('path-'+f)))
                records=[]
                risk=-1
                for t,(m,n) in enumerate(zip(moves[:159],notes[:159],strict=True)):
                    assert not isinstance(n,dict)
                    decision=dict(m['decision'])
                    if n[4] is not None:
                        decision['inputs']=n[4]
                    if 3+60.1*n[2]>=350 and risk<0:
                        risk=t
                    compute=base.SCALE*(m['wall_us']+n[5])/1000+15
                    records.append([m['observation'],decision,compute])
                for delay in DELAYS:
                    duration=[STEP+max(0.,ms+delay-100) for _,_,ms in records]
                    regular[delay].append((proof,win,risk,duration))
                checks=verify(dict(moves=records,scenarios=STRESS))
                for scenario,v in zip(STRESS,checks,strict=True):
                    sampled[scenario].append((proof,win,v['first'],v['duration']))
                    before=0<=v['first']<proof
                    errors[scenario].update(games_before_bound=int(before),route=v['route'],contact=v['contact'])
                    raw.append(dict(i=i,arm=a,period=scenario[0],phase=scenario[1],key_ms=scenario[2],
                                    extra_ms=scenario[3],first=v['first'],before_bound=int(before),
                                    route=v['route'],contact=v['contact']))
            reference[a]={}
            for delay,games in regular.items():
                result=windows(games)
                # One whole unsuccessful start through Bound. Estimate cost
                # over all assignments, even those that can't fit at session end.
                costs=np.array([10000+sum(v[:p])+(15 if p<159 else 0) for p,_,_,v in games])/1000
                result.update(start_s=float(costs.mean()),through159_s=float(np.mean(
                    [(10000+sum(v))/1000 for _,_,_,v in games])))
                reference[a][delay]=result
            base_case=reference[a][0]
            scheduled=summary[a]['sessions']['4-100']
            assert (base_case['starts'],base_case['hits'])==(scheduled['starts'],scheduled['hits'])
            assert abs(base_case['elapsed_s']-scheduled['mean_elapsed_s'])<.001
            stress[a]=[dict(scenario=s,**windows(sampled[s]),errors=dict(errors[s])) for s in STRESS]
    for a in ARMS:
        for d,r in reference[a].items():
            r['cost_ratio_to_stock']=r['start_s']/reference['wide'][0]['start_s']
            r['slot_ratio_needed']=reference['wide'][0]['slots159']/r['slots159'] if r['slots159'] else None
    base.report.save_csv(folder/'gravity.csv',raw)
    (folder/'clock.json').write_text(json.dumps(dict(reference=reference,stress=stress),indent=2)+'\n')
    for a in ARMS:
        print(a,reference[a][0])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    clock(p.parse_args().folder)
