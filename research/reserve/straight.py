"""Construct hard drop witnesses independently of the geometric enumeration."""
from functools import lru_cache
import gzip
import json
from pathlib import Path
import subprocess
import sys
from five import HERE, bags, minos

KEYS=('37815','62184')


def shapes():
    ans={(p,x):[] for p in minos for x in range(10)}
    for p,record in minos.items():
        cells=record['coords']
        for r in range(4):
            y0,x0=map(min,zip(*cells))
            for x in range(10-max(j-x0 for i,j in cells)):
                m=tuple(sum(1<<(j-x0+x) for i,j in cells if i==y)
                         for y in range(y0,max(i for i,j in cells)+1))
                if m[0].bit_count()==1:
                    ans[p,m[0].bit_length()-1].append((r,x,m[1:]))
            cells=[(-x,y) for y,x in cells]
    return ans


def solve(key):
    z=list(map(int,key))
    lookup=shapes()

    @lru_cache(None)
    def play(cap,h,hand,tail):
        if h==5:
            return ()
        b=cap+(0,)*5
        for piece,held in ((hand,tail[0]),(tail[0],hand)):
            if piece=='O':
                moves=[]
                for x in range(9):
                    bit=3<<x
                    y=max([0]+[j+1 for j,v in enumerate(cap) if v&bit])
                    moves.append((0,x,(0,)*y+(bit,bit)))
            else:
                if any(row>>z[h]&1 for row in b):
                    continue
                moves=lookup[piece,z[h]]
            for r,x,m in moves:
                if any(v&line for j,v in enumerate(m) for line in b[j:]):
                    continue
                q=list(b)
                for j,v in enumerate(m):
                    q[j]|=v
                q=[v for v in q if v!=1023]
                while q and q[-1]==0:
                    q.pop()
                rest=play(tuple(q),h+(piece!='O'),held,tail[1:])
                if rest is not None:
                    return ((piece,r,x,q),)+rest
        return None

    return {s:path for s in bags if (path:=play((),0,s[0],s[1:])) is not None}


def run(folder):
    a,b=map(solve,KEYS)
    union=set(a)|set(b)
    assert union==set(bags)
    req=[[s,k,v] for k,data in zip(KEYS,(a,b)) for s,v in data.items()]
    raw=subprocess.check_output(['node',HERE/'straight.mjs'],input=json.dumps(req).encode())
    results=json.loads(raw)
    assert len(results)==len(a)+len(b)
    (folder/'routes.json.gz').write_bytes(gzip.compress(raw,mtime=0))
    out=dict(counts=[len(a),len(b)],both=len(set(a)&set(b)),union=len(union),
        routes=len(results),locks=sum(len(r[2]) for r in results),
        max_keys=max(len(keys) for _,_,path in results for keys in path))
    (folder/'straight.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out)


if __name__=='__main__':
    run(Path(sys.argv[1]))
