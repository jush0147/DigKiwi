"""Compare fixed historical witnesses. These contribute no blind starts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

CASES=[('flux','15818451016100473251',159),('wide','18526576308197504',166),
       ('pivot','13435937666463390727',167)]


def traces(binary,arm,seed):
    mode=['--uniform'] if arm=='flux' else []
    raw=subprocess.check_output([binary,'--strategy',arm,'--seed',seed,'--trace','--limit','210',*mode])
    *rows,end=map(json.loads,raw.splitlines())
    assert end['status']=='finish'
    keys=[r['decision']['inputs'] for r in rows]
    states=[r['observation'] for r in rows]
    digest=sha256(json.dumps([keys,states],sort_keys=True).encode()).hexdigest()
    return dict(locks=len(rows),keys=sum(map(len,keys)),digest=digest),keys,states


def first(a,b):
    common=min(len(a),len(b))
    return next((i for i in range(common) if a[i]!=b[i]),None if len(a)==len(b) else common)


def run(folder,control,treatment):
    results={}
    for arm,seed,n in CASES:
        a,x,o=traces(control,arm,seed)
        b,y,p=traces(treatment,arm,seed)
        assert a['locks']==n and (arm!='flux' or a['keys']==729)
        results[arm]=dict(seed=seed,control=a,priority=b,first_keys=first(x,y),first_public=first(o,p))
    (folder/'compatibility.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ['folder','control','treatment']:
        parser.add_argument(arg,type=Path)
    run(**vars(parser.parse_args()))
