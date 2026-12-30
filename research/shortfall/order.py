"""Keep row removal order, forget all material above the compulsory prefix."""
from functools import lru_cache
from cover import poses
import sys,json
from pathlib import Path

def actions():
    table=set()
    for shape in poses():
        for x in range(11-max(shape).bit_length()):
            table.add(tuple(r<<x for r in shape))
    assert len(table)==162
    return sorted(table)

forms=actions()
@lru_cache(maxsize=16384)
def tiles(rows):
    # Tile touches the first requested row and cannot straddle a
    # pre-existing occupied cell. Spill above the prefix is thrown away.
    return sorted(set(f[:len(rows)] for f in forms if all(not x&y for x,y in zip(f,rows))),
                  key=lambda t:(-sum(x.bit_count()for x in t),t))

@lru_cache(maxsize=250000)
def allowed(rows,left):
    if not rows:return True
    n=sum(10-x.bit_count()for x in rows)
    required=n-4*(left-1)
    if required>4:return False
    for i in range(len(rows)):
        for f in tiles(rows[i:i+4]):
            if sum(x.bit_count()for x in f)<required:break
            updated=tuple(y for x,b in zip(rows[i:],f) if (y:=x|b)!=1023)
            if allowed(rows[:i]+updated+rows[i+len(f):],left-1):return True
    return False

def cost(rows):
    n=sum(10-x.bit_count()for x in rows)
    return next((i for i in range((n+3)//4,4) if allowed(rows,i)),4)

def analyze(folder):
    data=json.loads((folder/'barriers.json').read_bytes())
    cover=json.loads((folder/'cover.json').read_bytes())['byPrefix']
    costs={}
    for k,v in data.items():
        w=cost(tuple(map(int,k.split('/')))if k else ())
        assert min(cover[k][-1],4)<=w
        if len(v)==4:assert w<=v[3]
        costs[k]=w
    out={}
    for j,name in enumerate(['roots','qualified','historical']):
        def total(f):
            return sum(v[j]*f(cover[k],costs[k])for k,v in data.items())
        out[name]=dict(aboveCappedStatic=total(lambda b,y:y>b[-1]),
                       byFourImpossible=total(lambda b,y:y>3))
    return dict(cappedAt=4,summary=out,byPrefix=costs)
if __name__=='__main__':
    print(json.dumps(analyze(Path(sys.argv[1]))))
