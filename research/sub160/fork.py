"""Exploratory ablation. Replay a single differing root on the actual Wide suffix."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import time
from zipfile import ZipFile

import numpy as np
from draw import N,HERE,ARMS,name
from check import base


def run(folder,binary,raw):
    path=folder/'roots.jsonl.gz'
    saved=None if binary else list(map(json.loads,gzip.decompress(path.read_bytes()).splitlines()))
    cmd=['node',HERE/'fork.mjs']
    if binary:
        cmd.append(binary)
    data=[]
    rows=[]
    skipped=[]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        for i in range(N):
            games=[]
            for a in ARMS:
                if raw:
                    f=raw/name(i,a)
                    while not f.exists():
                        time.sleep(2)
                    blob=f.read_bytes()
                else:
                    with ZipFile(folder/'games.zip') as z:
                        blob=z.read(name(i,a))
                *moves,end=map(json.loads,gzip.decompress(blob).splitlines())
                assert end['seed']==json.loads((folder/'draw.json').read_bytes())['seeds'][i]
                games.append(moves)
            wide,carry=games
            t=base.first(wide,carry)
            if t is None or t>117 or min(map(len,games))<=t+42:
                skipped.append(i)
                continue
            o=wide[t]['observation']
            keys=carry[t]['decision']['inputs']
            job=dict(wide=[m['observation'] for m in wide],horizon=t+42,
                     path=[[o,keys,carry[t+1]['observation']['remaining']]])
            if saved is not None:
                job['replay']=saved[len(data)]['turns']
            proc.stdin.write(json.dumps(job).encode()+b'\n')
            proc.stdin.flush()
            output=proc.stdout.readline()
            d=json.loads(output)
            assert d['locked']==t+42 and len(d['remaining'])==42
            data.append(output)
            row=dict(i=i,locked=t)
            for n in [14,28,42]:
                row[f'wide{n}']=o['remaining']-wide[t+n]['observation']['remaining']
                row[f'forced{n}']=o['remaining']-d['remaining'][n-1]
                row[f'carry{n}']=o['remaining']-carry[t+n]['observation']['remaining']
            rows.append(row)
        proc.stdin.close()
        assert proc.wait()==0
    blob=b''.join(data)
    if binary:
        path.write_bytes(gzip.compress(blob,mtime=0))
    else:
        assert blob==gzip.decompress(path.read_bytes())
    base.report.save_csv(folder/'roots.csv',rows)
    report=dict(n=len(rows),excluded=skipped)
    for a in ['forced','carry']:
        report[a]={}
        both=np.ones((2,len(rows)),dtype=bool)
        for n,k in [(14,9),(28,18),(42,27)]:
            x,y=[np.array([r[f'{b}{n}'] for r in rows]) for b in [a,'wide']]
            both &= np.array([x>=k,y>=k])
            report[a][n]=dict(delta=base.delta(x,y),crossing=base.paired_hit(x>=k,y>=k))
        report[a]['joint']=base.paired_hit(*both)
    (folder/'roots.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(rows),skipped)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    p.add_argument('--raw',type=Path)
    run(**vars(p.parse_args()))
