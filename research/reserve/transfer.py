"""Post-hoc paired diagnostics. Always resample complete openings."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np


def transfer(folder):
    def read(key):
        with (folder/f'{key}.csv').open() as f:
            return list(csv.DictReader(f))
    actions,worlds=read('actions'),read('worlds')
    assert len(worlds)==4*len(actions)
    for i,r in enumerate(actions):
        assert [(w['i'],w['piece'],w['hole']) for w in worlds[4*i:4*i+4]]==[
            (r['i'],str(j//2),str(j%2)) for j in range(4)]
    boot=np.random.default_rng(816).integers(len(actions),size=(10000,len(actions)))
    def ci(x):
        return dict(mean=float(x.mean()),ci95=np.quantile(x[boot].mean(1),[.025,.975]).tolist())
    m=np.array([int(w['merge']) for w in worlds])
    out=dict(n=len(actions),merges=int((m>0).sum()),before6=int(((m>0)&(m<=6)).sum()))
    for metric in ('digs','utility'):
        y=np.array([float(w[metric]) for w in worlds]).reshape(-1,4)
        # Within a grid only opposite corners have both streams independent.
        opposite=y[:,::-1]
        vote=y>0
        u=dict(win=int(vote.sum()),lose=int((y<0).sum()),tied=int((y==0).sum()),
            repeat_win=int((vote&(opposite>0)).sum()),reverse=int((vote&(opposite<0)).sum()),
            variance_noise=ci(((y-opposite)**2/2).mean(1)),signal_square=ci((y*opposite).mean(1)))
        for j,k in enumerate(['same','new_holes','new_pieces','new_both']):
            alt=y[:,np.arange(4)^j]
            u[k]=ci((alt*vote).mean(1))
        out[metric]=u
    (folder/'transfer.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    transfer(**vars(p.parse_args()))
