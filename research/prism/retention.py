"""One intervention versus repeating the policy, at the first eligible disagreement."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from draw import HERE,N,name
from check import base
from sub160.score import stop
from scout.collect import rpc,store,lines


def assess(folder,binary,raw,arm):
    file=folder/f'{arm}-interventions.jsonl.gz'
    stored={} if binary else {r['i']:r for r in lines(file)}
    seeds=json.loads((folder/'draw.json').read_bytes())['seeds']
    def chunk(offset):
        cmd=['node',HERE.parent/'scout/fork.mjs','wide']+([binary] if binary else [])
        data=[]
        with rpc(cmd) as ask:
            for i in range(offset,N,3):
                def read(a):
                    f=name(i,a)
                    if raw:
                        blob=(raw/f).read_bytes()
                    else:
                        with ZipFile(folder/'games.zip') as z:
                            blob=z.read(f)
                    return base.pack.split(blob,seeds[i],a)[0]
                w,s=read('wide'),read(arm)
                t=base.first(w,s)
                if t is None or t>=min(stop(w),stop(s)) or t>117 or t+42>=min(len(w),len(s)):
                    reason=('identical' if t is None else 'past_bound' if t>=min(stop(w),stop(s))
                            else 'too_late' if t>117 else 'short')
                    data.append((i,reason))
                    continue
                assert w[t]['observation']==s[t]['observation']
                o=w[t]['observation']
                job=dict(wide=[m['observation'] for m in w],horizon=t+42,
                         path=[[o,s[t]['decision']['inputs'],s[t+1]['observation']['remaining']]])
                if not binary:
                    job['replay']=stored[i]['turns']
                out=ask(job)
                assert out['locked']==t+42 and len(out['turns'])==41
                rejoin=out['reunion']
                if rejoin is not None:
                    assert out['turns'][rejoin-1:]==[m['decision'] for m in w[t+rejoin:t+42]]
                row=dict(i=i,locked=t,reunion=rejoin)
                for h in (20,42):
                    for a,source in [('wide',w),(arm,s)]:
                        row[a+str(h)]=o['remaining']-source[t+h]['observation']['remaining']
                    row['single'+str(h)]=o['remaining']-out['remaining'][h-1]
                data.append((i,(row,dict(out,i=i))))
        return data
    with ThreadPoolExecutor(3) as pool:
        cases=sorted(x for chunk in pool.map(chunk,range(3)) for x in chunk)
    rows=[case[0] for _,case in cases if isinstance(case,tuple)]
    logs=[case[1] for _,case in cases if isinstance(case,tuple)]
    if binary:
        store(file,logs)
    else:
        assert logs==list(stored.values())
    if rows:
        base.report.save_csv(folder/f'{arm}-interventions.csv',rows)
    report=dict(n=len(rows),excluded={str(i):c for i,c in cases if isinstance(c,str)},
                rejoined={h:sum(r['reunion'] is not None and r['reunion']<=h for r in rows)
                          for h in [7,20,42]})
    for label in (('single',arm) if rows else []):
        report[label]={}
        for h,cuts in [(20,(12,13)),(42,(26,27))]:
            x,y=[np.array([r[a+str(h)] for r in rows]) for a in (label,'wide')]
            report[label][h]=dict(mean=base.delta(x,y),**{f'ge{k}':base.paired_hit(x>=k,y>=k) for k in cuts})
    (folder/f'{arm}-interventions.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['n'],report['rejoined'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    p.add_argument('--raw',type=Path)
    for arm in ('scout','prism'):
        assess(**vars(p.parse_args()),arm=arm)
