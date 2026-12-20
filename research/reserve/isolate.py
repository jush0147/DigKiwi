"""Regression witness for dependence on the hidden-hole argument of the pieces-only diagnostic."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile


def test(folder,binary):
    cases=[]
    path=Path(__file__).resolve().parent.parent/'strata/results/games.zip'
    with ZipFile(path) as z:
        for i in range(48):
            g=map(json.loads,gzip.decompress(z.read(f'{i:03}-wide.jsonl.gz')).splitlines())
            obs=next((r['observation'] for r in g if 'observation' in r and
                      r['observation']['garbage_rows']==3 and r['observation']['hold']),None)
            if obs:
                cases.append(dict(i=i,obs=obs))
    prompt=''.join(json.dumps(c['obs'])+'\n' for c in cases)
    out=subprocess.check_output([binary],text=True,input=prompt)
    for c,(a,b,masked) in zip(cases,map(json.loads,out.splitlines()),strict=True):
        c.update(a=a,b=b,masked=masked,changed=a[0]!=b[0])
    summary=dict(n=len(cases),first_action=sum(c['changed'] for c in cases),
                 cost=sum(c['a'][1]!=c['b'][1] for c in cases),nodes=sum(c['a'][2]!=c['b'][2] for c in cases))
    print(summary)
    (folder/'isolation.json').write_text(json.dumps(dict(summary=summary,cases=cases),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    test(**vars(p.parse_args()))
