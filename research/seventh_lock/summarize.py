"""Join the two enclosures by exact opening, then check the small rules."""
from collections import Counter
import json
from pathlib import Path
import sys
from inputs import BAGS, KINDS

tmp = Path(sys.argv[1])
out = tmp/'data'
mirror = str.maketrans('JLSZ','LJZS')
index = {}
table = Counter()
rows = []
for key in range(4):
    def read(name):
        return [s.split() for s in (tmp/f'{name}{key}').read_text().splitlines()]
    for src,lo,hi in zip(read('h'),read('low'),read('upper'),strict=True):
        j,b = int(src[0]),src[1]
        assert [str(j),b] == hi[:2] and hi == lo[:4] and len(hi)==4
        assert (j,b) not in index
        mask,score = map(int, hi[2:])
        f = ''.join(v for i,v in enumerate(KINDS) if mask>>i&1)
        assert 0 <= score <= len(f)
        if mask!=127:
            assert j in (10,989)
            types = f if j==10 else ''.join(sorted(f.translate(mirror)))
            assert types in ('','IJ','IJTZ','IJLTZ')
            assert (lo[4]=='-')==(not mask)
            table[len(f),score]+=1
        else:
            assert score==7
        index[j,b]=f,score
        rows.append((j,b,' '.join([f'{j:03}']+lo[1:])))
assert len(index)==13908
(out/'routes.txt').write_text(''.join(x+'\n' for j,b,x in sorted(rows)))
# The other 3,874,092 inputs all have a certificate of length at most six.
def bad(b):
    return b[-2:] in ('IL','OL','SL','TL','LS','LO','TO') or (
        b[-2:] in ('OS','SO') and b[-3] in 'ILT')
asymmetry=[]
for b in BAGS:
    flip=b.translate(mirror)
    lf,ls=index.get((10,b),(KINDS,7))
    rf,rs=index.get((989,flip),(KINDS,7))
    assert (ls<7)==bad(b)==(rs<7)
    if (len(lf),ls)!=(len(rf),rs):
        asymmetry.append([b,lf,ls,flip,rf,rs])
for j in (10,989):
    for suffix_length in (2,3):
        rules={}
        mixed=set()
        for b in BAGS:
            k=b[-suffix_length:]
            val=index.get((j,b),(KINDS,7))[1]<7
            if rules.setdefault(k,val)!=val:
                mixed.add(k)
        assert len(mixed)==(2 if suffix_length==2 else 0)
assert (out/'cuts.txt').read_text().splitlines()[:3]==[
    '10 IJSOZTL 99 2','66 723 99 103','66 2594 99 99']
n=sum(table.values())
report=dict(total=810*4800,at_most_six=810*4800-len(index),
            worst_seven=len(index)-n,worst_eight=n,
            frontier=[[f,s,x] for (f,s),x in sorted(table.items())],
            late_hits=sum(f*x for (f,s),x in table.items()),
            safe_hits=sum(s*x for (f,s),x in table.items()),
            conflict=sum(x for (f,s),x in table.items() if f>s),
            complete_loss=sum(x for (f,s),x in table.items() if f and not s),
            score_asymmetry=asymmetry)
(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
print({k:v for k,v in report.items() if k!='score_asymmetry'})
print('asymmetric pairs',len(asymmetry))
