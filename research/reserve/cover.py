"""Check whether a fixed menu of hole prefixes covers every allowed source."""
import gzip
from itertools import combinations
import json
from pathlib import Path
import sys
from five import templates,check,bags

folder=Path(sys.argv[1])
entries=[row.split() for row in gzip.decompress((folder/'five.txt.gz').read_bytes()).decode().splitlines()]
best=max(int(r[1]) for r in entries)
assert best<len(bags)
patterns={k.zfill(5):v[0] for k,_,*v in entries if v}
forms=templates()
out={}
for key,n,*_ in entries:
    if int(n)==best:
        k=key.zfill(5)
        s=check(tuple(map(int,k)),forms)
        assert s.count('1')==best
        patterns[k]=s
        out[k]=[b for b,flag in zip(bags,reversed(s),strict=True) if flag=='0']
pair=next((a,b) for a,b in combinations(sorted(patterns,key=lambda k:-patterns[k].count('1')),2)
          if (int(patterns[a],2)|int(patterns[b],2)).bit_count()==len(bags))
for k in pair:
    assert patterns[k]==check(tuple(map(int,k)),forms)
result=dict(best=best,excluded=out,cover=pair,counts=[patterns[k].count('1') for k in pair])
(folder/'cover.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)
