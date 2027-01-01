"""Check every branch at the two extremal points and the public input law."""
from certify import games,src,holes,advance,TYPES,checkstep
import json,sys
from collections import Counter
from itertools import permutations
o=next(games(src,[14]))[2][189]['observation']
initial=o['current']+''.join(o['next'])
possible=set(map(''.join,permutations(TYPES,3)))
points=json.load(open(sys.argv[1]))['frontier']
out=[]
for p in points:
    first={}
    seen=set()
    count=Counter()
    for v in p['wins']:
        w=v['word']
        assert w in possible and w not in seen
        seen.add(w)
        a=o
        q=initial+w+''.join(z for z in TYPES if z not in w)+TYPES
        for t,(step,keys)in enumerate(zip(v['path'],v['keys'],strict=True)):
            assert first.setdefault((t,w[:t]),keys)==keys
            b=advance(a,keys,q[t:],holes(a))
            checkstep(a,b,step,keys)
            a=b
            count['locks']+=1
        assert a['remaining']==0 and not any(a['rows'][15:])
        assert len(v['keys']) in [8,9]
        count['early']+=int(len(v['keys'])<=8)
        count['wins']+=1
    assert (count['early'],count['wins'])==(p['early'],p['all'])
    out.append(dict(first=first[0,''],prefixes=len(first),actual='TIZ'in seen,**count))
print(json.dumps(out,indent=2))
