"""Isolated evaluation of two Wide binaries. Their original traces both say wide."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

import numpy as np

import cadence
import draw
from wide_draw import ARMS, N, jobs, name, validate, check

# Only adapt the mapping from binary labels to the original player name.
# pack validates the 175 prefix and report validates the 161 projection.
def validate_trace(blob,seed,arm):
    assert arm in ARMS
    return check(blob,seed,'wide')


draw.N,draw.SIZES,draw.jobs,draw.check=N,{a:N for a in ARMS},jobs,validate_trace
TOOLS=draw.HERE.parent/'tail_value'
sys.path.append(str(TOOLS))
import pack
from tail_value.analyze import Prefix, upper
import report
from comparison import contrast
from tail_stats import paired_hit


def by_binary(blob,seed,arm):
    assert arm in ARMS
    return pack.archive.check(blob,seed,'wide')


def summarize(folder,info):
    report.check=by_binary
    digest=json.loads((folder/'physics.json').read_bytes())['games_sha256']
    assert sha256((folder/'games.zip').read_bytes()).hexdigest()==digest
    rows=[]
    times={a:[] for a in ARMS}
    differences=[]
    with ZipFile(folder/'games.zip') as z:
        for i,seed in enumerate(info['seeds']):
            moves={}
            for a in ARMS:
                view=Prefix(z,i,a,seed)
                r=report.load(view,i,a,seed,report.rates())['row']
                end=view.end
                r.update(status175=end['status'],locks175=end['pieces'],digs175=end['cleared'],
                         finish175=int(end['status']=='finish'))
                rows.append(r)
                turns,_,_=pack.split(z.read(name(i,a)),seed,a)
                times[a].extend(t['wall_us']/1000 for t in turns)
                moves[a]=turns
            first=None
            for t,(m,n) in enumerate(zip(moves['wide'],moves['priority'])):
                assert m['observation']==n['observation']
                if m['decision']['inputs']!=n['decision']['inputs']:
                    first=t
                    break
            if first is None:
                assert len(moves['wide'])==len(moves['priority'])
            differences.append(dict(i=i,first_locked=first,delta=rows[-1]['digs']-rows[-2]['digs']))
    report.save_csv(folder/'paired.csv',rows)
    report.save_csv(folder/'differences.csv',differences)
    scale=cadence.calibration(draw.HERE/'results')['scale']
    result={}
    for a in ARMS:
        sample=[r for r in rows if r['arm']==a]
        assert len(sample)==N
        data=list(cadence.games(folder,a))
        sessions=cadence.simulate(data,scale,3.68,100,'finish161')
        for cap in ['2','3']:
            s=sessions[cap]
            s['upper95']=upper(s['sessions'],s['hits'])
        hits=sum(r['hit'] for r in sample)
        q=np.array(times[a])
        finishes=[r['locks175'] for r in sample if r['finish175']]
        result[a]=dict(n=N,hits=hits,upper95=upper(N,hits),
                       digs=float(np.mean([r['digs'] for r in sample])),
                       ge90=sum(r['digs']>=90 for r in sample),finish175=len(finishes),
                       best=min(finishes,default=None),locks=len(q),ms_per_start=float(q.sum()/N),
                       linux_ms=np.quantile(q,[.5,.95,.99,1],method='inverted_cdf').tolist(),
                       sessions=sessions)
    def both(k):
        return [np.array([r[k] for r in rows if r['arm']==a]) for a in ARMS[::-1]]
    delta=both('digs')[0]-both('digs')[1]
    result.update(D=contrast(*both('digs')),finish175=paired_hit(*both('finish175')),
                  changed=sum(r['first_locked'] is not None for r in differences),
                  better=int((delta>0).sum()),worse=int((delta<0).sum()),ties=int((delta==0).sum()))
    (folder/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['archive','extended','report'])
    p.add_argument('folder',type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument('--follow',action='store_true')
    args=p.parse_args()
    info=json.loads((args.folder/'draw.json').read_bytes())
    if args.command=='archive':
        validate(info['seeds'])
        pack.audit(args.folder,raw=args.raw,follow=args.follow)
    elif args.command=='extended':
        sys.argv=[sys.argv[0],str(args.folder)]
        runpy.run_path(str(TOOLS/'extended.py'),run_name='__main__')
    else:
        summarize(args.folder,info)
