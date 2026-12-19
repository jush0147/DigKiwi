"""Recompute the direct forecast with independent board, bag and integer tree code."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from collect import HERE,calls,read
sys.path.append(str(HERE.parent/'ledge'))
from value import predict

SHAPES=json.loads((HERE.parents[1]/'support/guideline.json').read_bytes())['minos']
MASK=(1<<64)-1


def after(o,move):
    swap=move['inputs'][0]=='Hold'
    assert move['piece']==o['hold' if swap else 'current']
    cells=SHAPES[move['piece']]['coords']
    for _ in range(move['rotation']):
        cells=[(-x,y) for y,x in cells]
    bottom=min(y for y,x in cells)
    left=min(x for y,x in cells)
    rows=o['rows'].copy()
    for y,x in cells:
        r=move['row']+y-bottom
        col=move['column']+x-left
        assert 0<=r<20 and 0<=col<10 and rows[r] & (1<<col)==0
        rows[r]|=1<<col
    dug=rows[:o['garbage_rows']].count(1023)
    assert dug<=1
    old=o['garbage_rows']-dug
    g=9 if 1023 not in rows else max(3,old)
    keep=[r for r in rows if r!=1023]
    visible=[o['current'],*o['next']]
    length=o['locked']%7
    excluded=visible[-length:] if length else []
    possible=[p for p in 'IOTSZJL' if p not in excluded]
    count=len(possible)
    for j in range(count*((7+count-1)//count)):
        board=keep.copy()
        rng=(0xac719a53ebd249ef*(1+j))&MASK

        for _ in range(g-old):
            while True:
                rng^=(rng<<13)&MASK
                rng^=rng>>7
                rng^=(rng<<17)&MASK
                row=1023^(1<<(((rng>>32)%18+1)//2))
                if row!=board[0]:
                    board.insert(0,row)
                    break
        yield dict(rows=(board+[0]*20)[:20],garbage_rows=g,locked=o['locked']+1,
                   remaining=o['remaining']-dug,current=o['next'][0],
                   hold=o['current' if swap else 'hold'],next=o['next'][1:]+[possible[j%count]])


def verify(folder,rpc,features):
    jobs=read(folder/'jobs.jsonl.gz')
    obs=[j['observed'] for j in jobs]
    expected=np.array(read(folder/'signals.jsonl.gz'))
    actions=[calls(rpc,obs,'--strategy',a) for a in ['wide','flux']]
    starts=[]
    states=[]
    for j,a,b in zip(jobs,*actions,strict=True):
        assert j['actions']==[a['inputs'],b['inputs']]
        for m in (a,b):
            n=len(states)
            states.extend(after(j['observed'],m))
            starts.append((slice(n,len(states)),j['observed']['remaining']-states[n]['remaining']))
    x=np.array(calls(features,states))
    digs=np.concatenate([np.full(s.stop-s.start,d) for s,d in starts])
    values=[]
    for arm in [0,1]:
        z=np.column_stack((np.full(len(x),arm),x))
        if arm==0:
            values.append(predict(z,folder/'mean.txt')+1000*digs)
        for target in [12,13]:
            f=np.column_stack((z,target-digs))
            p=predict(f,folder/'curve.txt')
            values.append(np.rint(1e6/(1+np.exp(-p/1000))).astype(int))
    v=np.column_stack([*values[:3],values[3]+2*values[4]])
    sides=np.stack([v[s].sum(axis=0)//(s.stop-s.start) for s,_ in starts])
    np.testing.assert_array_equal(sides[1::2]-sides[::2],expected[:,1:5])
    print(len(jobs),'paired direct forecasts matched across',len(states),'hypothetical spawns')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ['folder','rpc','features']:
        parser.add_argument(k,type=Path)
    verify(**vars(parser.parse_args()))
