"""Compare geometry on identical archived observations. No new games or rates."""
import argparse
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import access
import probe
import scan


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def observations(folder,bins):
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        for name in ['games.zip','matched.csv','consequences.jsonl.gz']:
            (out/name).symlink_to((folder/name).resolve())
        access.run(out,bins/'reach_features')
        scan.run(out,bins/'reach_features')
        swaps=rows(out/'access.csv')
        assert all(a['actual']==b['actual'] for a,b in zip(
            swaps,rows(folder/'access.csv'),strict=True))
        return dict(mismatches=[r for r in swaps if r['actual']!=r['beam1']],
                    scan=json.loads((out/'scan.json').read_bytes()),exceptions=rows(out/'scan.csv'))


def decisions(folder,bins):
    # Reconstruct the old Reach choices from the committed first-action jobs.
    jobs=iter(map(json.loads,gzip.open(folder/'jobs.jsonl.gz')))
    frozen=iter(rows(folder/'decisions.csv'))
    before=[]
    positions=[]
    for i,seed,arm,turns,*_ in probe.examples(folder,False):
        for t in probe.TIMES:
            rec=next(frozen)
            assert rec['i']==str(i) and rec['t']==str(t)
            o=turns[t]['observation']
            base=turns[t]['keys']
            choice=base
            if int(rec['changed']):
                job=next(jobs)
                assert job['observed']==o and job['actions'][0]==base
                choice=job['actions'][1]
            positions.append(o)
            before.append((i,t,base,choice))
    assert next(jobs,None) is next(frozen,None) is None
    changed=[]
    for (i,t,base,choice),after in zip(before,probe.calls(
            bins/'pivotal_probe',positions,'reach'),strict=True):
        action=after['reach']['decision']['inputs']
        if action!=choice:
            changed.append(dict(i=i,t=t,pivot=base,frozen=choice,patched=action))
    return dict(n=len(before),differences=changed)


def run(folder,bins):
    result=observations(folder,bins)
    result['decisions']=decisions(folder,bins)
    (folder/'priority.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('bins',type=Path)
    run(**vars(p.parse_args()))
