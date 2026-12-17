"""At every G rescue, measure what P would have played on exactly that observation."""
from pathlib import Path
import gzip,sys,subprocess,json,csv
folder=Path(__file__).resolve().parent
rows=[]
for i in range(8):
    src=gzip.decompress((folder/"raw"/f"{i:02}-G.gz").read_bytes())
    meta,*ts,end=map(json.loads,src.splitlines())
    with gzip.open(folder/"raw"/f"{i:02}-P.gz") as f:
        ps=list(map(json.loads,f))[1:-1]
    common=True
    for t in ts:
        j=t["turn"]
        if t["profile"].get("rescue"):
            if common:
                p=ps[j]
            else:
                cmd=["prlimit","--cpu=30:30","--",Path(sys.argv[1]).resolve()/"zero_local",
                     meta["args"][0],"R6","probe","batch=0","skip-discarded","reuse=1",f"focus={j}","staged"]
                _,p,_=map(json.loads,subprocess.check_output(cmd,input=src).splitlines())
                (folder/f"counter-{i}-{j+1}.json").write_text(json.dumps(p,separators=(",",":"))+"\n")
            assert all(t[k]==p[k] for k in ("rows","cur","hold","q","mask","g","draws","remaining","spawned"))
            assert p["profile"]["six"][0]+12==t["profile"]["six"][0]
            rows.append(dict(index=i,lock=j+1,replay=int(not common),changed=int(t["path"]!=p["proposal"])))
        common=common and j<len(ps) and t["path"]==ps[j]["path"]
with (folder/"rescues.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(len(rows),[r for r in rows if r["changed"]])
