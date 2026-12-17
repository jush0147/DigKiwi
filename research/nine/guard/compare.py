"""Check the initial common histories, stopping separately at each pair's first different input."""
import csv,gzip,json,subprocess,sys
from pathlib import Path
folder=Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent/"staged"))
from check import read,risk,survivors

rows=[]
for i in range(8):
    src=folder/"raw"/f"{i:02}-R6.gz"
    games={arm:read(folder/"raw"/f"{i:02}-{arm}.gz") for arm in ("R","R6","P","G")}
    row=dict(index=i,**{a:g[-1]["pieces"] for a,g in games.items()})
    row.update(rescues=sum(t["profile"].get("rescue",False) for t in games["G"][1:-1]))
    for a,b in (("R6","P"),("R6","G"),("P","G")):
        key=a+"_"+b
        row[key]=None
        row[key+"_rank"]=None
        row[key+"_shared_rescues"]=0
        for x,y in zip(games[a][1:-1],games[b][1:-1]):
            assert all(x[k]==y[k] for k in ("turn","rows","cur","hold","mask","draws","q","remaining","g","spawned"))
            rescue=y["profile"].get("rescue",False)
            row[key+"_shared_rescues"]+=int(rescue)
            if a=="P":
                assert y["profile"]["six"][0]==x["profile"]["six"][0]+12*int(rescue)
            if x["path"]==y["path"]:
                continue
            turn=x["turn"]
            row[key]=turn+1
            if a=="P":
                assert rescue
                break
            before,after=y["profile"]["pilot"]
            assert before>after
            cmd=["prlimit","--cpu=30:30","--",Path(sys.argv[1]).resolve()/"zero_local",
                 games[a][0]["args"][0],"R6","probe","batch=0","skip-discarded","reuse=1",f"focus={turn}"]
            srcbytes=gzip.decompress(src.read_bytes())
            _,t,_=map(json.loads,subprocess.check_output(cmd,input=srcbytes).splitlines())
            assert t["proposal"]==x["path"] and t["profile"]["six"]==x["profile"]["six"]
            d=t["draw"]
            scores=dict(d["scores"])
            first=next(iter(scores))
            keep=survivors(scores)
            if b=="G":
                assert rescue==(first not in keep)
                keep.add(first)
            assert (before,after)==(len(scores),len(keep)) and d["chosen"] not in keep
            opts=["staged"]+(["protect-first"] if b=="G" else [])
            _,u,_=map(json.loads,subprocess.check_output(cmd+opts,input=srcbytes).splitlines())
            assert u["proposal"]==y["path"] and u["profile"]["six"]==y["profile"]["six"]
            assert dict(u["draw"]["scores"])=={k:v[:16 if k in keep else 4] for k,v in scores.items()}
            assert u["draw"]["chosen"]==min(keep,key=lambda k:(risk(scores[k]),k))
            row[key+"_rank"]=list(scores).index(d["chosen"])+1
            (folder/f"miss-{i}-{b}.json").write_text(json.dumps(t,separators=(",",":"))+"\n")
            break
        else:
            assert len(games[a])==len(games[b])
    del row["P_G_rank"],row["R6_P_shared_rescues"]
    rows.append(row)
with (folder/"paired.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
