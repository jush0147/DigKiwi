"""Test unresolved leaves after committing just the sixth lock, granting perfect info."""
from tree import read,query,here,json
from run import complete,history,check_bags
from concurrent.futures import ThreadPoolExecutor

def test(job):
    row,next_piece=job
    p,o,c=row["pick"],row["order"],row["head"]
    h,*ts,end=read(f"extra-{p}-{int(o=='IS')}.gz")
    stream=complete(list(history(ts[:6]))[-1]+o+c+next_piece,"tree-audit")
    check_bags(stream)
    t=ts[6]
    assert t["hold"] and t["draws"]==13 and set(t["deadline"])=={" "}
    req=dict(rows=t["rows"],hold=t["hold"],g=t["g"],stream=list(stream[7:17]),
             cap=8,limit=2000000,disable_roof=True)
    result=query("--offline-physical",req)
    print(p,o,c,result["tests"],flush=True)
    assert result["tests"][0][1]=="PROVED-UNSAT"
    return dict(spawn=next_piece,pick=p,order=o,head=c,req=req,result=result)

rows=json.loads((here/"tree.json").read_text())
with ThreadPoolExecutor(2) as pool:
    out=list(pool.map(test,[(r,s) for r in rows if not r["result"]["route"]
                            for s in "IOTSZJL" if s!=r["head"]]))
assert len(out)==54
(here/"upper.json").write_text(json.dumps(out,indent=2)+"\n")
