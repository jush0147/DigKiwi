"""Re-audit both full games and compare measured CPU on the same runner."""
from full import folder,verify
import csv,gzip,json
from statistics import mean

rows=[]
for i in range(0,12,3):
    ref=gzip.decompress((folder.parent/"six/raw"/f"{i:02}-R6.gz").read_bytes())
    r=dict(index=i)
    for a in ("base","fast"):
        raw=gzip.decompress((folder/"full"/f"{i:02}-{a}.gz").read_bytes())
        e=verify(raw,ref)
        _,*ts,_=map(json.loads,raw.splitlines())
        r["pieces"]=e["pieces"]
        r[a+"_s"]=e["cpu_us"]/1e6
        r[a+"_nodes"]=sum(t["nodes"] for t in ts)
        r[a+"_pimc_s"]=sum(stage[1] for t in ts for stage in t["profile"]["stages"] if stage[0]=="pimc")/1e6
        r[a+"_peak_mib"]=e["image_peak_kib"]/1024
    r["saved"]=1-r["fast_s"]/r["base_s"]
    rows.append(r)
with (folder/"full.csv").open("w") as f:
    w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print({k:mean(r[k] for r in rows) for k in rows[0]})
