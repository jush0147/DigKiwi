"""Exploratory two-by-two ablation of the first Sprint / V2 Wide disagreement."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile
import numpy as np

from draw import HERE,N,name
from check import base

POLICIES={'s':'sprint','w':'wide_v2'}


def run(folder,binary):
    path=folder/'cross.jsonl.gz'
    seeds=json.loads((folder/'draw.json').read_bytes())['seeds']
    saved={} if binary else {r['i']:r for r in map(json.loads,gzip.decompress(path.read_bytes()).splitlines())}
    def chunk(task):
        offset,cont=task
        swap='s' if cont=='w' else 'w'
        cmd=['node',HERE/'fork.mjs',POLICIES[cont]]
        if binary:
            cmd.append(binary/('sprint-decide' if cont=='s' else 'windows-decide'))
        results={}
        with ZipFile(folder/'games.zip') as z, subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
            for i in range(offset,N,3):
                orig,alt=[base.pack.split(z.read(name(i,a)),seeds[i],a)[0] for a in (POLICIES[cont],POLICIES[swap])]
                t=base.first(orig,alt)
                if t is None or t>117 or min(len(orig),len(alt))<=t+42:
                    continue
                o=orig[t]['observation']
                assert o==alt[t]['observation']
                job=dict(wide=[m['observation'] for m in orig],horizon=t+42,
                        path=[[o,alt[t]['decision']['inputs'],alt[t+1]['observation']['remaining']]])
                if not binary:
                    job['replay']=saved[i][cont]['turns']
                proc.stdin.write(json.dumps(job).encode()+b'\n')
                proc.stdin.flush()
                out=json.loads(proc.stdout.readline())
                assert out['locked']==t+42 and len(out['remaining'])==42 and len(out['turns'])==41
                row=dict(i=i,locked=t)
                for n in (14,28,42):
                    row[cont+cont+str(n)]=o['remaining']-orig[t+n]['observation']['remaining']
                    row[swap+cont+str(n)]=o['remaining']-out['remaining'][n-1]
                r=out['reunion']
                if r is not None:
                    assert out['turns'][r-1:]==[m['decision'] for m in orig[t+r:t+42]]
                row['return_'+cont]=r
                results[i]=row,out
            proc.stdin.close()
            assert proc.wait()==0
        return cont,results
    rows={}
    logs={}
    with ThreadPoolExecutor(3) as pool:
        for cont,pairs in pool.map(chunk,[(i,k) for k in ('w','s') for i in range(3)]):
            for i,(row,out) in pairs.items():
                rows.setdefault(i,{}).update(row)
                logs.setdefault(i,dict(i=i))[cont]=out
    data=[rows[i] for i in sorted(rows)]
    if binary:
        path.write_bytes(gzip.compress(b''.join(json.dumps(logs[i]).encode()+b'\n' for i in sorted(logs)),mtime=0))
    else:
        assert logs==saved
    base.report.save_csv(folder/'cross.csv',data)
    result=dict(n=len(data),excluded=sorted(set(range(N))-set(rows)),
                rejoined={k:sum(r['return_'+k] is not None for r in data) for k in POLICIES})
    for n in (14,28,42):
        def v(k):
            return np.array([r[k+str(n)] for r in data])
        s,w=v('ss')-v('ws'),v('sw')-v('ww')
        result[n]=dict(means={k:float(v(k).mean()) for k in ('ss','ws','sw','ww')},
                       sprint_follow=base.delta(v('ss'),v('ws')),wide_follow=base.delta(v('sw'),v('ww')),
                       policies=base.delta(v('ss'),v('ww')),interaction=base.delta(s,w),
                       opposite=int(sum(s*w<0)),same_nonzero=int(sum(s*w>0)),both_ties=int(sum((s==0)&(w==0))))
    (folder/'cross.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    run(**vars(p.parse_args()))
