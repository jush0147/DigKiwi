"""Author checks on the proof inequality and the ninth dig, beyond the tiny oracle."""
import gzip,json,sys
from pathlib import Path
from oracle import odd,erase
from regression import feasible
from tapes import read

def check_masks():
    n=0
    for y in range(1024):
        x=y
        while True:
            extra=y^x
            assert odd(x)<=odd(y)+odd(1023^extra)
            n+=1
            if not x:break
            x=(x-1)&y
    assert n==3**10
    return n

def check_games():
    root=Path(__file__).resolve().parent
    rows=[]
    for k in ['confirm','revised']:
        for z in gzip.decompress((root/k/'prefixes.gz').read_bytes()).splitlines():
            g=json.loads(z)
            p,generator=g['p'],g['arm']
            h,q,_=read(root/('blind' if k=='revised' else k)/generator/f'{p:02}.jsonl.gz')
            target=g['both'][8]
            assert feasible(9,target,h,q)
            assert not feasible(9,target-1,h,q)
            rows.append((k,p,g['h'],target))
            erase.cache_clear()
            if len(rows)%32==0:print('checked',len(rows),file=sys.stderr)
    assert len(rows)==256
    return rows
print(json.dumps(dict(mask_pairs=check_masks(),ninth=check_games())))
