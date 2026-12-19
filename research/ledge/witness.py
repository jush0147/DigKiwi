"""Exploratory counterfactuals at every Flux/Wide disagreement from lock 120 on the 159 replay."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from forks import calls, worlds

SEED='15818451016100473251'


def generate(folder,play,decide,host):
    *turns,end=map(json.loads,subprocess.check_output(
        [play,'--strategy','flux','--seed',SEED,'--uniform','--trace']).splitlines())
    assert end['status']=='finish' and end['pieces']==len(turns)==159
    keys=[m['decision']['inputs'] for m in turns]
    obs=[m['observation'] for m in turns[120:]]
    wide=calls(decide,obs,'--strategy','wide')
    jobs=[]
    for o,w in zip(obs,wide,strict=True):
        t=o['locked']
        assert w['action']=='play' and o['hold']
        if w['inputs']==keys[t]:
            continue
        serial=json.dumps(o,sort_keys=True,separators=(',',':')).encode()
        extra=hashlib.shake_256(b'DigKiwi/Ledge/witness/v1\0'+serial).digest(32*16)
        pairs=worlds(o)+list(struct.iter_unpack('<QQ',extra))
        assert len(set(pairs))==64
        for subset in [[None]]+[pairs[j:j+4] for j in range(0,64,4)]:
            jobs.append(dict(seed=SEED,uniform=True,prefix=keys[:t],observed=o,
                             actions=[keys[t],w['inputs']],worlds=subset))
    assert len(jobs)>0
    result={}
    for strategy in ['flux','wide']:
        paths=calls(host,jobs,strategy,'--through-161')
        result[strategy]=paths
        print(strategy,len(paths),flush=True)
    raw=json.dumps(dict(jobs=jobs,paths=result),separators=(',',':')).encode()
    (folder/'witness.json.gz').write_bytes(gzip.compress(raw,mtime=0))


def summarize(folder):
    archive=json.loads(gzip.decompress((folder/'witness.json.gz').read_bytes()))
    jobs=archive['jobs']
    assert set(archive['paths'])=={'flux','wide'}
    report=[]
    for offset in range(0,len(jobs),17):
        group=jobs[offset:offset+17]
        job=group[0]
        o=job['observed']
        t=o['locked']
        left=o['remaining']
        assert job['worlds']==[None] and job['uniform'] and job['seed']==SEED
        assert all(dict(j,worlds=[None])==job for j in group)
        assert len(group)==17 and all(len(j['worlds'])==4 for j in group[1:])
        assert len({tuple(w) for j in group[1:] for w in j['worlds']})==64
        assert t>=120 and job['actions'][0]!=job['actions'][1] and len(job['prefix'])==t
        row=dict(locked=t,remaining=left,actions=job['actions'])
        for strategy,paths in archive['paths'].items():
            all_pairs=[p for a in paths[offset:offset+17] for p in a]
            assert len(paths)==len(jobs) and len(all_pairs)==65
            def score(trial):
                gain,dead,history=trial
                assert gain==sorted(gain) and 0<=gain[-1]<=left
                assert len(history)==len(gain)-1 and not dead
                for n,(obs,upper) in enumerate(history,1):
                    assert obs['locked']==t+n and obs['remaining']==left-gain[n-1]
                assert len(gain)==161-t or gain[-1]==left
                return (t+len(gain) if gain[-1]==left else None,100-left+gain[-1],gain[min(19,len(gain)-1)])
            original, *worlds64=[[score(turn) for turn in pair] for pair in all_pairs]
            if strategy=='flux':
                assert original[0][:2]==(159,100)
            def side(k):
                return dict(hits=sum(pair[k][0] is not None for pair in worlds64),
                            mean161=sum(pair[k][1] for pair in worlds64)/64,
                            gain20=sum(pair[k][2] for pair in worlds64)/64)
            row[strategy]=dict(original=[s[:2] for s in original],flux_first=side(0),wide_first=side(1),
                               both=sum(a[0] is not None and b[0] is not None for a,b in worlds64),
                               lost=sum(a[0] is not None and b[0] is None for a,b in worlds64),
                               gained=sum(a[0] is None and b[0] is not None for a,b in worlds64))
        report.append(row)
    (folder/'witness.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--builds',nargs=3,type=Path,metavar=('PLAY','DECIDE','HOST'))
    args=p.parse_args()
    if args.builds:
        generate(args.folder,*args.builds)
    summarize(args.folder)
