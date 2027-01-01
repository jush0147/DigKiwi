"""Geometric superset of all terminal paths in the start 14 example."""
from certify import TYPES,shape,holes,games,src
from proof import geometric,can_supply,value
import sys,hashlib,json,gzip
from itertools import permutations

o=next(games(src,[14]))[2][189]['observation']
q=o['current']+''.join(o['next'])
assert q=='LITOSZ'and o['hold']=='J' and o['remaining']==6
if sys.argv[1]=='emit':
    for key,rows in shape.items():print(*key,len(rows),*rows)
    cap=o['rows'][6:]
    while cap and not cap[-1]:cap.pop()
    print('end14',1,2_000_000_000,1_000_000,9,6,TYPES.index(o['hold']),sum(1<<(p*2)for p in range(7)),
          len(cap),*cap,*holes(o),*map(TYPES.index,q))
    sys.exit()

def read(f):
    words=[''.join(w)for w in permutations(TYPES,3)]
    relaxed={}
    physical={}
    with open(f)as stream:
        assert next(stream).strip()=='B end14'
        for line in stream:
            a=line.split()
            if a[0]=='E':break
            assert a[0]=='R'
            route=tuple(tuple(map(int,a[j:j+4]))for j in range(1,len(a),4))
            ix=[j for j,w in enumerate(words)if can_supply(o,route,w)]
            assert route not in relaxed
            relaxed[route]=ix
            if geometric(o,route,False):physical[route]=ix
    assert a[0]=='E'and a[-1]=='1' and len(relaxed)==int(a[-2])
    alt=(5,1,2,1)
    ref=(5,1,1,-1)
    def count(paths,m,k):return len({i for r,ix in paths.items()if r[0]==m and len(r)<=k for i in ix})
    def actual(paths,m):return sum(1 for r,ix in paths.items()if r[0]==m and words.index('TIZ')in ix)
    def entry(route,ix):return ','.join(str(j)for m in route for j in m)+'|'+','.join(map(str,ix))
    digest=hashlib.sha256(('\n'.join(sorted(entry(r,ix)for r,ix in physical.items()))+'\n').encode()).hexdigest()
    assert digest==json.load(open(sys.argv[3]))['digest']
    bounds={}
    for first in sorted({r[0]for r in physical}):
        bounds['/'.join(map(str,first))]=[value({r:ix for r,ix in physical.items() if r[0]==first and len(r)<=h},words) for h in (8,9)]
    # Both coordinate maxima can be attained simultaneously for each fixed first move.
    expected={r['stem']:r['points']for r in json.load(open(sys.argv[3]))['perFirst']}
    assert {k:[v]for k,v in bounds.items()}==expected
    print(json.dumps(dict(upper=bounds,visits=int(a[2]),relaxed=len(relaxed),legal=len(physical),digest=digest,
        counts=[dict(mode=name,ref8=count(paths,ref,8),ref9=count(paths,ref,9),alt8=count(paths,alt,8),
           alt9=count(paths,alt,9),refActual=actual(paths,ref),altActual=actual(paths,alt))
            for name,paths in [('relaxed',relaxed),('legal',physical)]]),indent=2))
read(sys.argv[2])
