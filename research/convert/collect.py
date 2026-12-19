"""Collect two-by-two paired labels. Only the offline host receives the jobs."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'reach'))
from probe import calls


def pack(path,rows):
    data=''.join(json.dumps(row,separators=(',',':'))+'\n' for row in rows)
    path.write_bytes(gzip.compress(data.encode(),mtime=0))


def read(path):
    return list(map(json.loads,gzip.open(path)))


def candidates(folder,rpc):
    rows=[]
    with ZipFile(HERE.parent/'tail_value/results/games.zip') as z:
        for i in range(480):
            *turns,end=map(json.loads,gzip.decompress(z.read(f'{i:03}-wide.jsonl.gz')).splitlines())
            assert end['source']=='reject'
            for slot in range(6):
                t=12+slot*18+(i*7+slot*5)%18
                if len(turns)<=t:
                    continue
                o=turns[t]['observation']
                if o['remaining']<=20 or not o['hold'] or any(o['rows'][o['garbage_rows']+6:]):
                    continue
                raw=hashlib.shake_256(f'convert-1/{i}/{slot}'.encode()).digest(16)
                rows.append(dict(i=i,t=t,seed=end['seed'],prefix=[a['decision']['inputs'] for a in turns[:t]],
                                 observed=o,worlds=[struct.unpack('<QQ',raw)]))
    for r in rows:
        r['actions']=[]
    for arm in ['wide','flux']:
        print('decisions',arm,len(rows),flush=True)
        for j in range(0,len(rows),256):
            batch=rows[j:j+256]
            preds=calls(rpc,[r['observed'] for r in batch],'--strategy',arm)
            for r,m in zip(batch,preds,strict=True):
                assert m['action']=='play'
                r['actions'].append(m['inputs'])
    selected=[r for r in rows if r['actions'][0]!=r['actions'][1]]
    # Draw positions without considering the paired outcomes. Keep the split by opening.
    selected.sort(key=lambda r:hashlib.sha256(f"convert-split/{r['i']}/{r['t']}".encode()).digest())
    info=dict(eligible=len(rows),differ=len(selected),sampled=min(640,len(selected)))
    pack(folder/'jobs.jsonl.gz',selected[:640])
    (folder/'sample.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info,flush=True)


def label(folder,host):
    jobs=read(folder/'jobs.jsonl.gz')
    for j in range(0,len(jobs),32):
        batch=jobs[j:j+32]
        for arm in ['wide','flux']:
            target=folder/f'{arm}-{j:03}.jsonl.gz'
            if not target.exists():
                data=calls(host,batch,arm)
                pack(target,data)
            print(j,arm,flush=True)
    for arm in ['wide','flux']:
        rows=[x for j in range(0,len(jobs),32) for x in read(folder/f'{arm}-{j:03}.jsonl.gz')]
        assert len(rows)==len(jobs)
        pack(folder/(arm+'.jsonl.gz'),rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--rpc',type=Path)
    p.add_argument('--host',type=Path)
    args=p.parse_args()
    if args.rpc:
        candidates(args.folder,args.rpc)
    if args.host:
        label(args.folder,args.host)
