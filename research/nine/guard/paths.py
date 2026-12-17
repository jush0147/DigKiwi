"""Same 144 decisions as staged/check.py, record sampled prefixes without playing them."""
import csv,gzip,json,subprocess,sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

folder=Path(__file__).resolve().parent
def probe(i):
    src=gzip.decompress((folder.parent/"handover/raw"/f"{i:02}-R6.gz").read_bytes())
    seed=json.loads(src.splitlines()[0])["args"][0]
    cmd=["prlimit","--cpu=120:120","--",Path(sys.argv[1]).resolve()/"zero_local",seed,
         "R6","probe","batch=0","skip-discarded","reuse=1"]
    _,*ts,end=map(json.loads,subprocess.check_output(cmd,input=src).splitlines())
    assert len(ts)==18 and end["status"]=="finish"
    with gzip.open(folder.parent/"staged/probes"/f"{i:02}-full.gz") as f:
        _,*ref,_=map(json.loads,f)
    out=[]
    for t,r in zip(ts,ref,strict=True):
        assert all(t[k]==r[k] for k in ("turn","rows","g","hold","cur","q","mask","proposal","nodes"))
        d=t["draw"]
        paths=d.pop("prefix",[])
        assert d==r["draw"] and len(paths)==len(d.get("next",[]))
        votes=[]
        for (a,w,p,n),v in zip(paths,d.get("next",[]),strict=True):
            assert [a,w,p[0]]==v and n>=6 and all(p)
            if a==d["chosen"]:
                votes.append([w,p,n])
        out.append(dict(turn=t["turn"],votes=votes))
    with (folder/"probes"/f"{i:02}.gz").open("xb") as f:
        f.write(gzip.compress(json.dumps(out).encode(),mtime=0))
    print(i,flush=True)

if len(sys.argv)>1:
    (folder/"probes").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(probe,range(8)))

rows=[]
lengths=Counter()
for i in range(8):
    with gzip.open(folder/"probes"/f"{i:02}.gz") as f:
        records=json.load(f)
    with gzip.open(folder.parent/"staged/probes"/f"{i:02}-full.gz") as f:
        _,*ref,_=map(json.loads,f)
    for j,(rec,t) in enumerate(zip(records,ref,strict=True)):
        votes=rec["votes"]
        assert rec["turn"]==t["turn"] and len({w for w,p,n in votes})==len(votes)<=16
        limit=5 if t["hold"] is None else 6
        lengths.update(n for w,p,n in votes)
        row=dict(index=i,lock=t["turn"]+1,window=limit,votes=len(votes),
                 within=sum(n<=limit for w,p,n in votes))
        for k in range(2,7):
            row[f"distinct{k}"]=len({tuple(p[:k-1]) for w,p,n in votes}) if k<=limit else ""
        # Observe what a fresh full search did on that trajectory, never feed it back.
        if j%3!=2 and len(votes)==16 and row["distinct2"]==1:
            nxt=ref[j+1]["draw"]
            row["same_next"]=int(nxt["roots"][nxt["chosen"]]==votes[0][1][0])
        else:
            row["same_next"]=""
        row["same_three"]=""
        if j%3==0 and len(votes)==16 and row["distinct3"]==1:
            actual=[z["draw"]["roots"][z["draw"]["chosen"]] for z in ref[j+1:j+3]]
            row["same_three"]=int(actual==votes[0][1][:2])
        rows.append(row)
with (folder/"paths.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(Counter(r["votes"] for r in rows),lengths,sum(r["within"] for r in rows))
for k in range(2,7):
    counts=Counter(r[f"distinct{k}"] for r in rows if r["votes"]==16 and r["window"]>=k)
    print(k,counts[1],counts.total())
print(Counter(r["same_next"] for r in rows))
print(Counter(r["same_three"] for r in rows))
