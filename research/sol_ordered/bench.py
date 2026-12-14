"""Store complete paired samples. Compare every non-timing field, not aggregate scores."""
import gzip, hashlib, json, random, statistics, subprocess, sys
from collections import Counter
from pathlib import Path

BASE=Path(__file__).resolve().parent
REPO=BASE.parents[1]
BIN=REPO/'target/visible100/release/examples/sol_ordered'
DATA=BASE/'data'
sys.path.insert(0,str(BASE.parent/'sol_veto'))
from screen import check_transition, resource_margin, BAG
assert __debug__
assert hashlib.sha256((REPO/'models/spatial_bc4.txt').read_bytes()).hexdigest()=='d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412'


def stable(x):
    if isinstance(x,dict):
        return {k:stable(v) for k,v in x.items() if k not in ('mode','ns','cpu_ns','setup_ns','wall')}
    if isinstance(x,list):
        return [stable(v) for v in x]
    return x


def audit(data):
    ref=data['runs'][0]
    assert all(stable(ref)==stable(r) for r in data['runs'])
    trace=data['prefix']+ref['trace']
    for i,t in enumerate(trace):
        o=t['o']
        assert i==o['n']
        nxt=trace[i+1]['o'] if i+1<len(trace) else ref['exit']
        check_transition(o,t['cmd'],nxt)
        if i<len(data['prefix']):
            continue
        calls=t['calls']
        assert calls[0]['o']==o and not calls[0]['after_hold']
        first=calls[0]['out'][-1]
        if len(calls)==2:
            x=calls[1]['o']
            assert first[0]=='Hold' and o['h'] is None and calls[1]['after_hold']
            assert x['rows']==o['rows'] and x['h']==o['q'][0] and x['q']==o['q'][1:]+[nxt['q'][-2]]
            assert x['mask']==((o['mask']^(1<<x['q'][-1])) or 127)
            assert t['cmd']==(['Hold']+calls[1]['out'][-1] if calls[1]['out'] else first)
        else:
            assert len(calls)==1 and first==t['cmd']
        for c in calls:
            b=c['profile']['branches']
            assert b['actual_remaining']==o['r'] and b['root_hold_available']!=c['after_hold']
            if c['scores']:
                assert len(c['worlds'])==16 and len(c['scores'])==b['root_pimc_slots']
                assert all(len(w)==16 for _,_,w in c['scores'])
    for r in data['runs']:
        assert r['ns']==sum(c['ns'] for t in r['trace'] for c in t['calls'])


def save(path,d):
    with path.open('xb') as f:
        f.write(gzip.compress(json.dumps(d,separators=(',',':')).encode(),mtime=0))


def run(split,i,candidate,mode):
    dev=split=='dev'
    seed=(13982001000 if dev else 13982002000)+i
    n=[0,80][i-1] if dev else [15,65,90][(i-1)%3]
    steps=1 if dev else 2
    order=(['ALHBb','BHLAb'][i-1] if dev else ('AXXA' if i%2 else 'XAAX').replace('X',candidate)+candidate.lower())
    if split=='clean':
        order='AA'
    path=DATA/f'{split}{i}.json.gz'
    if mode=='--ingest':
        assert dev
        d=json.load(open('/tmp/ord%d.json'%i))
    elif mode=='--check':
        d=json.load(gzip.open(path))
    else:
        executable=BIN if split!='clean' else BIN.with_name('sol_ordered_clean')
        d=json.loads(subprocess.check_output([executable,str(seed),str(n),str(steps),order],cwd=REPO))
    assert d['seed']==seed and len(d['prefix'])==n and len(d['runs'][0]['trace'])==steps
    assert order==''.join(r['mode'] for r in d['runs'])
    audit(d)
    if split=='clean':
        other=json.load(gzip.open(DATA/f'val{i}.json.gz'))
        assert stable(other['prefix'])==stable(d['prefix']) and stable(other['runs'][0])==stable(d['runs'][0])
    if mode in ('--write','--ingest'):
        save(path,d)
    elif mode=='--compare':
        assert stable(d)==stable(json.load(gzip.open(path)))
    else:
        assert mode=='--check'
    print(split,i,order,[round(r['ns']/1e9,4) for r in d['runs']],flush=True)


if __name__=='__main__':
    split,mode,candidate=sys.argv[1:4]
    for i in list(map(int,sys.argv[4:])) or range(1,3 if split=='dev' else 7):
        run(split,i,candidate,mode)
