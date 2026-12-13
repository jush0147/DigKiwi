"""Replay both searches at their first different move, when observations still match."""
from check import folder,read,save,survivors,risk
from pathlib import Path
import subprocess,json,sys,gzip

rows=[]
for i in range(8):
    src=folder/"raw"/f"{i:02}-R6.gz"
    a,b=read(src),read(folder/"raw"/f"{i:02}-P.gz")
    common=cuts=0
    row=dict(index=i,R6=a[-1]["pieces"],P=b[-1]["pieces"],divergence=None,
             roots=None,kept=None,rank=None,gap4=None,gap16=None)
    for x,y in zip(a[1:-1],b[1:-1]):
        for k in ("turn","rows","cur","hold","mask","draws","q","remaining","g","spawned"):
            assert x[k]==y[k]
        common+=1
        before,after=y["profile"].get("pilot",(0,0))
        cuts+=int(before>after)
        if x["path"]==y["path"]:
            continue
        assert before>after
        cmd=["prlimit","--cpu=30:30","--",Path(sys.argv[1]).resolve()/"zero_local",a[0]["args"][0],
             "R6","probe","batch=0","skip-discarded","reuse=1",f'focus={x["turn"]}']
        _,t,end=map(json.loads,subprocess.check_output(cmd,input=gzip.decompress(src.read_bytes())).splitlines())
        assert t["proposal"]==x["path"] and t["profile"]["six"]==x["profile"]["six"]
        d=t["draw"]
        scores=dict(d["scores"])
        keep=survivors(scores)
        best=d["chosen"]
        assert (len(scores),len(keep))==(before,after) and best not in keep
        alt=min(keep,key=lambda k:(risk(scores[k]),k))
        _,u,_=map(json.loads,subprocess.check_output([*cmd,"staged"],input=gzip.decompress(src.read_bytes())).splitlines())
        assert u["proposal"]==y["path"] and u["profile"]["six"]==y["profile"]["six"]
        assert u["draw"]["chosen"]==alt
        assert dict(u["draw"]["scores"])=={k:v[:16 if k in keep else 4] for k,v in scores.items()}
        row.update(divergence=common,roots=before,kept=after,rank=list(scores).index(best)+1,
                   gap4=risk(scores[best][:4])-min(risk(v[:4]) for v in scores.values()),
                   gap16=risk(scores[alt])-risk(scores[best]))
        (folder/f"miss-{i}.json").write_text(json.dumps(t,separators=(",",":"))+"\n")
        break
    else:
        assert len(a)==len(b)
    rows.append(dict(**row,compared=common,cut=cuts))
save("paired.csv",rows)
