"""Fresh deals first. Resampling points are determined solely by the first
eligible difference of the two legal proposals on the same observation."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"finite9_landing"))
from fit import event
import landing
from landing import ex, pairs, check_pair, run

PREVIOUS=landing.DATA
DATA=HERE/"data"
CASES=[(t,s+i) for i in range(32) for t,s in (("fresh9",13214927001),("cap9",13267354001))]
assert len({s for _,s in CASES})==64
assert not {s for _,s in CASES}&{s for _,s in landing.CASES+landing.VALID}

def collect(out):
    rows=run("actual",[(t,s,a,0,0) for t,s in CASES for a in ("base","always")],out,data_dir=DATA)
    points=[(i,r) for i,(x,y) in enumerate(pairs(rows)) if (r:=event(x,y))]
    print("eligible",len(points),flush=True)
    jobs=[(*CASES[i],a,1047345001+10*i+j,r["lock"])
          for i,r in points[:8] for j in range(3) for a in ("base","once_plain160")]
    repeats=run("repeat",jobs,out,data_dir=DATA)
    for k,(x,y) in enumerate(pairs(repeats)):
        i,r=points[k//3]
        l=r["lock"]
        assert check_pair(x,y)==l
        for g,ref in zip((x,y),rows[2*i:2*i+2],strict=True):
            for u,v in zip(g["turns"][:l],ref["turns"][:l],strict=True):
                assert u["inputs"]==v["inputs"] and u["before"]==v["before"]
    return rows,points,repeats

if __name__=="__main__":
    collect(sys.argv[1])
