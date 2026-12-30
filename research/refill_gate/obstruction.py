"""Independent necessary condition when the cell above T is occupied."""
from verify import WORDS,records,read
from collections import Counter
from pathlib import Path
import json

def widths():
    pieces=json.loads(Path("../../support/guideline.json").read_text())["minos"]
    result={}
    for p,r in pieces.items():
        cells=r["coords"]
        choices=set()
        for _ in range(4):
            low=min(y for y,x in cells)
            foot=sorted(x for y,x in cells if y==low)
            assert foot==list(range(foot[0],foot[-1]+1))
            choices.add(len(foot))
            cells=[(-x,y) for y,x in cells]
        result[p]=sorted(choices)
    return result

feet=widths()
print("bottom widths",dict(sorted(feet.items())))
counts=Counter()
gate=read("gate",6)
reference=read("exact",1)
for j,(exit_id,s,path,_) in enumerate(records("refill_composition")):
    if len(path)!=6:
        continue
    _,_,b,_,h=path[-1]
    b0=b[0] if b else 0
    blocked=sum((1023^(1<<t))<<(10*t) for t in range(10) if b0 & ~s & (1<<t))
    gaps=1023^b0
    m=gaps.bit_count()
    run = not gaps or gaps==(gaps & -gaps)*((1<<m)-1)
    for i,(u,v,w) in enumerate(WORDS):
        yes=reference[j][i][0]
        a,bare,c,d,e,f=gate[j][i]
        assert not blocked & (bare|f)
        wrong = not run or (m not in feet[h] and m not in feet[u])
        if wrong:
            assert not d&blocked
        counts["blocked"]+=blocked.bit_count()
        counts["impossible by bottom width"]+=blocked.bit_count()*wrong
        counts["only first preparation"]+=(blocked&yes).bit_count()
        counts["lower"]+=(blocked&c).bit_count()
        counts["upper"]+=(blocked&d).bit_count()
        if u<v:
            diff=yes^reference[j][WORDS.index(v+u+w)][0]
            counts["order flips blocked"]+=(blocked&diff).bit_count()
            if run and m not in feet[h] and ((m in feet[u])!=(m in feet[v])):
                counts["order flips with width exclusion"]+=(blocked&diff).bit_count()
        if j==2918 and u+v+w in ("JOS","OJS"):
            print(j,h,u+v+w,"gaps",gaps,"T=8 Q=6",[(z>>86)&1 for z in [c,d,yes]])
print(dict(counts))
