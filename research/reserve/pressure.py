"""Additional checks on historical successes. Never pool these with new starts."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from draw import HERE
from score import session,proxy_stop,records
from model import OLD
from reserve import PPS


def history():
    rows=[]
    for label,arm in dict(OLD,scout='wide',prism='wide',strata='wide').items():
        p=HERE.parent/label/'results'
        with ZipFile(p/'games.zip') as z:
            for i,seed in enumerate(json.loads((p/'draw.json').read_bytes())['seeds']):
                *g,end=map(json.loads,gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines())
                assert seed==end['seed'] and end['status']=='finish'
                d=[100-r['observation']['remaining'] for r in g]+[100]
                rows.append(dict(r=dict(i=len(rows),pieces=len(g),proxy=proxy_stop(g),guard=len(g)),d=d))
    return rows


def run(folder,dev):
    old=history()
    new=records(folder)
    policies=['combo','renewal','guarded','reserve']
    out={}
    for sec,cap in [(180,3),(180,4),(150,4),(180,6)]:
        detail={}
        for pol in policies:
            result,e=session(old,[],pol,159,90,sec,cap,False)
            if pol=='combo':
                ref=e
            detail[pol]=dict(result,added=int((e>ref).sum()),lost=int((e<ref).sum()))
        out[f'{sec}/{cap}']=detail
    (dev/'pressure.json').write_text(json.dumps(out,indent=2)+'\n')
    # Splice a known 159-lock success into each possible launch position.
    # This is a positive control for speed and veto logic, never a new win.
    witness=json.loads((dev/'flux.json').read_bytes())['digs']
    assert len(witness)==160 and witness[-1]==100
    out={}
    for sec,cap in [(180,3),(180,4),(150,4),(180,6)]:
        detail={}
        for pol in ['base',*policies]:
            stats=Counter()
            for i in range(len(new)):
                offset=i//cap*cap
                window=new[offset:offset+cap]
                window[i-offset]=dict(r=dict(i=i,pieces=159,base=159,combo=159,guard=159),d=witness)
                trace=[]
                session(window,trace,pol,159,100,sec,cap,False)
                row=next((r for r in trace if r['i']==i),None)
                stats[row['reason'] if row else 'not_started']+=1
            detail[pol]=dict(stats)
        out[f'{sec}/{cap}']=detail
    (folder/'witness.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('dev',type=Path)
    run(**vars(p.parse_args()))
