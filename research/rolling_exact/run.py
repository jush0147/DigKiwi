"""Run the locked cases, verify replays and retain CPU and every decision certificate."""
import csv
import gzip
import json
from pathlib import Path
import resource
import subprocess
import sys

out=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()

def run(case,source,prefix,mode="certify"):
    data=gzip.decompress(source.read_bytes())
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    result=subprocess.check_output(["prlimit","--cpu=180:180","--",bins/"known_window",str(prefix),"96",mode],input=data)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    (out/f"{case}.jsonl.gz").write_bytes(gzip.compress(result,mtime=0))
    _,*rows,end=map(json.loads,result.splitlines())
    if end["status"] in ("cap","finish"):
        flag="--replay" if end["status"]=="finish" else "--replay-cap"
        subprocess.run([bins/"astra_9l",flag],input=result,check=True)
    plans=[p for r in rows for p in r.get("plans",[])]
    for r in rows[prefix:]:
        g=r["g"]
        assert g==r["remaining"] and all(v.bit_count()==9 for v in r["rows"][:g])
        assert all(a!=b for a,b in zip(r["rows"][:g-1],r["rows"][1:g]))
        for p in r["plans"]:
            chosen=[g-p["digs"],p["locks"]]
            assert len(p["keys"])==p["locks"]
            assert all(chosen<=v for v in (p["extended"],p["fresh"]) if v is not None)
            if p["extended"] is not None:
                assert p["extended"]<=p["old"]
                assert p["kept"]==(p["extended"]==chosen)
            d,k=p["digs"],p["locks"]
            horizon=6+int(r["hold"] is not None or p is not r["plans"][0])
            ruled={(a,b) for a,b,status,_,reason in p["queries"] if status=="PROVED-UNSAT"}
            assert p["certified"]==(d>0 and (d==p["upper"] or (d+1,horizon) in ruled)
                                      and (k==d or (d,k-1) in ruled))
    if case=="tail":
        assert (plans[0]["digs"],plans[0]["locks"],plans[0]["certified"])==(4,7,True)
    ref=json.loads(data.splitlines()[-1])
    base=len(data.splitlines())-2-prefix
    assert ref["status"]=="finish"
    return dict(case=case,baseline=base,pieces=end["pieces"],status=end["status"],decisions=len(plans),
                certified=sum(p["certified"] for p in plans),retained=sum(p["kept"] for p in plans),
                improved=sum(p["exact_improved"] for p in plans),cpu_s=cpu)

if __name__=="__main__":
    rows=[run("tail",out.parent/"zero_local/raw/7-A.jsonl.gz",181)]
    for i in range(4):
        rows.append(run(f"fresh-{i}",out/f"base-{i}.jsonl.gz",i))
    with (out/"summary.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
        writer.writeheader();writer.writerows(rows)
