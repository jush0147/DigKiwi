"""Evaluation only. Recover the revealed tapes from full game records."""
from pathlib import Path
import sys,gzip,json

def read(path):
    with gzip.open(path) as f:
        data=[json.loads(l) for l in f]
    end=data[-1]
    assert end['status']=='finish' and end['cleared']==100
    rows=[r.get('observation',r)for r in data[:-1] if 'observation' in r or 'q' in r]
    assert end['pieces']==len(rows)
    pieces=holes=''
    times=[]
    for n,r in enumerate(rows):
        d=100-r['remaining']
        if d==len(times)+1:times.append(n)
        assert d==len(times)
        g=r.get('g',r.get('garbage_rows'))
        cur=r.get('cur',r.get('current'))
        suffix=cur+''.join(r.get('q',r.get('next')))
        new=''.join(str((1023^x).bit_length()-1)for x in reversed(r['rows'][:g]))
        a=n+int(r['hold'] is not None)
        assert pieces[a:]==suffix[:len(pieces)-a]
        assert holes[d:]==new[:len(holes)-d]
        pieces=pieces[:a]+suffix
        holes=holes[:d]+new
    assert len(holes)==100 and len(times)==99 and all(x!=y for x,y in zip(holes,holes[1:]))
    assert all(len(set(pieces[j:j+7]))==len(pieces[j:j+7])for j in range(0,len(pieces),7))
    return holes,pieces,times+[len(rows)]

if __name__=='__main__':
    for f in sys.argv[1:]:
        h,p,t=read(f)
        print(h,p)
