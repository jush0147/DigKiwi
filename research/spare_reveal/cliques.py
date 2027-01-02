"""Short lower and upper certificates for the alphabet sizes without partition search."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys,gzip,json
from direct import mass
from forward import expand
from records import emit,games

folder=Path(sys.argv[1])
proof=[]
def verify(i,o,items,t,code,pairs):
    worlds=list(expand(o,items,t,Counter()))
    groups=[[j for j,label in enumerate(code) if label==c] for c in sorted(set(code))]
    full=t['best'][6]
    assert mass(worlds,t['g'],groups)==full
    for a,b in sorted(pairs):
        value=mass(worlds,t['g'],[(a,b)])
        assert value<=full
        if value<full:
            pairs.remove((a,b))
            proof.append(dict(symbols=len(groups),map=code,i=i,t=t['t'],first=a,second=b,
                              full=full,merged=value,unit=t['unit']))

z=json.load(gzip.open(folder/'ex50.data.gz'))
pairs=set(combinations([0,2,3,4,5,9],2))
verify(50,z['o'],z['items'],z['result'],'0012340005',pairs)
assert not pairs and len(proof)==15
pairs=set(combinations([0,2,3,5,6,7,8],2))
for i,end,obs,trials in games():
    for t in trials:
        z=json.loads(next(sys.stdin))
        assert (i,t['t'])==(z['i'],z['t'])
        if t['best'][5]==t['best'][6]:continue
        verify(i,obs[t['t']][0],z['items'],t,'0012334560',pairs)
assert not sys.stdin.read().strip()
assert not pairs and len(proof)==36
emit(folder/'cliques.csv',proof)
