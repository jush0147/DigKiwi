"""Post hoc sensitivity to the choice of policy after the first move."""
import argparse
import gzip
import json
from pathlib import Path
import numpy as np

from probe import calls, save
from resample import worlds, load, describe


def run(folder,binary):
    rows=load(folder,'synthetic.csv')
    jobs=list(map(json.loads,gzip.open(folder/'jobs.jsonl.gz')))
    focus=[k for k,r in enumerate(rows) if (r['i'],r['t'])==('112','110')]
    assert len(focus)==1
    k=focus[0]
    # The shared comparison uses the first eight worlds for every job.
    # Examine all 32 on the largest observed loss, chosen after the fact.
    tasks=[]
    for index,job in enumerate(jobs):
        draws=worlds(job['observed'])[:32 if index==k else 8]
        for n in range(0,len(draws),4):
            tasks.append(dict(job,worlds=draws[n:n+4]))
    records=[]
    summary={}
    for arm in ('kite','wide','pivot','reach'):
        file=folder/f'follow-{arm}.jsonl.gz'
        if arm=='kite':
            samples=list(map(json.loads,gzip.open(folder/'synthetic.jsonl.gz')))
        else:
            if binary:
                results=iter(calls(binary,tasks,arm))
                samples=[]
                for index in range(len(jobs)):
                    samples.append([pair for _ in range(8 if index==k else 2)
                                    for pair in next(results)])
                assert next(results,None) is None
                data=''.join(json.dumps(p,separators=(',',':'))+'\n' for p in samples)
                file.write_bytes(gzip.compress(data.encode(),mtime=0))
            samples=list(map(json.loads,gzip.open(file)))
        diffs=[]
        for index,(row,part) in enumerate(zip(rows,samples,strict=True)):
            assert len(part)==(32 if index==k or arm=='kite' else 8)
            assert all(len(path)==20 and not dead for pair in part for path,dead in pair)
            x=np.array([[path for path,_ in pair] for pair in part])
            delta=x[:,1]-x[:,0]
            diffs.append(delta[:8,-1])
            records.append(dict(arm=arm,i=row['i'],t=row['t'],**describe(delta[:8,-1])))
            if index==k:
                summary[arm]=dict(focus20=describe(delta[:,-1]),focus15=describe(delta[:,14]))
        summary[arm].update(common8=describe(np.array(diffs)),others8=describe(np.delete(diffs,k,axis=0)))
        print(arm,summary[arm]['focus20'],summary[arm]['common8'],flush=True)
    save(records,folder/'follow.csv')
    (folder/'follow.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    run(**vars(p.parse_args()))
