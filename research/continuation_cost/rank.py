"""Offline alternative witness, scored with a ridge fit on four older Wide panels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'shortlists'))
from boards import check, rules, cap, holes, encode, table
import repair as R
import json, gzip, subprocess
import numpy as np

def job(o):
    c=cap(o)
    return (holes(o),o['current']+''.join(o['next']),o['hold'],o['garbage_rows'],len(c),*c)

def fit(b,path):
    x=[];y=[];used=set(R.SEEDS)
    for group in ['frontier5','equal_time','delay','deadline_cost']:
        folder=R.BASE.parent/group/'blind'
        for i in range(64):
            records=[json.loads(z) for z in gzip.open(folder/f'{i:02}.jsonl.gz')]
            end=records.pop()
            assert end['seed'] not in used and end['strategy']=='wide'
            used.add(end['seed'])
            a=[z['observation'] for z in records]
            for o,later in zip(a,a[12:]):
                if o['remaining']>=15 and o['locked']>=6 and o['hold']:
                    x.append(job(o))
                    y.append(o['remaining']-later['remaining'])
    raw=subprocess.check_output([b/'exit','fit'],text=True,input=encode([*rules(),*x]))
    m=np.fromstring(raw,sep=' ').reshape(len(y),-1)
    assert m.shape[1]==56
    z=m-m.mean(0)
    w=np.linalg.solve(z.T@z+500*np.eye(z.shape[1]),z.T@(y-np.mean(y)))
    result=dict(rows=len(m),weights=np.rint(w*1e6).astype(int).tolist())
    path.write_text(json.dumps(result,indent=2)+'\n')
    print('fit',len(m),np.std(y),np.std(y-z@w))
    return result['weights']

def due(r):
    v=[tuple(map(int,x.split('/'))) for x in r['targets'].split()]
    return [max([0]+[n for n,k in v if k<=j]) for j in range(7)]

def rank(b,d):
    weights=fit(b,d/'weights.json')
    jobs=[];meta=[]
    for i,events in enumerate(R.roots()):
        a=R.tape(i)
        for t,(r,p) in events.items():
            o=a[t]['observation']
            jobs.append((*job(o),*due(r)))
            meta.append((i,t,o,r,p))
    lines=subprocess.check_output([b/'exit'],text=True,input=encode([*rules(),weights,*jobs])).splitlines()
    reports=[];plans=[];todo=[]
    for (i,t,o,r,p),line in zip(meta,lines,strict=True):
        count,score,*moves=line.split()
        todo.append((o,'',moves))
        reports.append(dict(i=i,t=t,leaves=count,score=score,moves=' '.join(moves)))
    for offset in range(0,len(todo),128):
        for k,(steps,g,h) in enumerate(check(todo[offset:offset+128]),offset):
            i,t,o,r,p=meta[k]
            assert all(sum(a['digs'] for a in steps[:j])>=n for j,n in enumerate(due(r)))
            plans.append([i,t,[a['keys'] for a in steps]])
    assert len(plans)==len(todo)
    table(d/'rank.csv',reports)
    R.write(d/'rank.gz',plans)
    print('paths',len(plans),sum(int(x['leaves']) for x in reports),'leaves')

def play(b,d):
    ranked={(i,t):p for i,t,p in R.read(d/'rank.gz')}
    def intervention(i,t,o,r,p):
        return [ranked[i,t]]
    R.collect(b,d/'ranked',intervention)
if __name__=='__main__':
    b,d=map(Path,sys.argv[1:3])
    rank(b,d)
    if 'play' in sys.argv:play(b,d)
