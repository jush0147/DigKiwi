"""Offline certificates. A failed bounded positive search never implies UNSAT."""
import csv
import gzip
import json
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

out = Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent/"finite_cert"))
from probe import placements

@lru_cache(None)
def exclude(board,g,q,h,used,target,budget):
    if target>min(g,sum(p!="O" for p in q+(h or ""))) or target>budget:
        return "UNSAT-count"
    if target==0:
        return "possible"
    spare=budget-target
    if spare>1 or g+max(3,len(board)-g)+4*spare>=19:
        return "unchecked"
    @lru_cache(None)
    def dfs(b,left,pos,held,i):
        if left==g-target:
            return True
        extra=budget-i-(left-(g-target))
        if extra<0: return False
        cur=q[pos] if pos<len(q) else None
        choices=[]
        if cur: choices.append((cur,pos+1,held))
        if not (used and i==0):
            if held: choices.append((held,pos+1,cur))
            elif pos+1<len(q): choices.append((q[pos+1],pos+2,cur))
        for p,j,h2 in choices:
            for nxt,rows in placements(b,left,p,extra):
                if dfs(nxt,rows,j,h2,i+1):return True
        return False
    result=dfs(board,g,0,h,0)
    dfs.cache_clear()
    return "possible" if result else "UNSAT-geometry"

def main():
    output=[]
    for file in sorted((out/"raw").glob("*.gz")):
        for r in map(json.loads,gzip.open(file)):
            for i,p in enumerate(r.get("plans",[])):
                q=r["cur"]+"".join(r["q"]) if i==0 else r["q"][0]+"".join(r["after_hold_queue"])
                held=r["hold"] if i==0 else r["cur"]
                board=list(r["rows"])
                while board[-1]==0:board.pop()
                g=r["g"]
                assert all(x.bit_count()==9 for x in board[:g])
                assert all(a!=b for a,b in zip(board[:g-1],board[1:g]))
                d,k=p["digs"],p["locks"]
                chosen=[g-d,k]
                assert len(p["keys"])==k and chosen==min(v for v in [p["extended"],p["fresh"]] if v is not None)
                if p["extended"] is not None:
                    assert p["extended"]<=p["old"]
                    assert p["kept"]==(p["extended"]<=p["fresh"])
                a=exclude(tuple(board),g,q,held,i>0,d+1,len(q)+int(held is not None))
                b=exclude(tuple(board),g,q,held,i>0,d,k-1)
                exact=a.startswith("UNSAT") and b.startswith("UNSAT")
                assert not p["certified"] or exact
                output.append(dict(case=file.name,turn=r["turn"],post_hold=i,digs=d,locks=k,
                                   more=a,shorter=b,optimal=exact,kept=p["kept"]))
    with (out/"certificates.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=output[0].keys(),lineterminator="\n")
        w.writeheader();w.writerows(output)
    print(len(output),Counter(r["optimal"] for r in output))
if __name__=="__main__": main()
