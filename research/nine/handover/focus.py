"""Re-evaluate the first divergent lock using the full 6R shortlist."""
import csv,gzip,json,subprocess,sys
from pathlib import Path

folder=Path(__file__).resolve().parent
with (folder/"paired.csv").open() as f:
    for r in csv.DictReader(f):
        if not r["first_change"]:
            continue
        i,j=int(r["index"]),int(r["first_change"])
        src=gzip.decompress((folder/"raw"/f"{i:02}-R6.gz").read_bytes())
        events=list(map(json.loads,src.splitlines()))
        u=list(map(json.loads,gzip.open(folder/"raw"/f"{i:02}-U.gz")))[j]["contest"]
        raw=subprocess.check_output([Path(sys.argv[1]).resolve()/"zero_local",events[0]["args"][0],
            "R6","probe","batch=0","skip-discarded","reuse=1",f"focus={j-1}"],input=src)
        _,t,end=map(json.loads,raw.splitlines())
        assert t["proposal"]==events[j]["path"] and t["turn"]==j-1
        assert t["profile"]["six"]==events[j]["profile"]["six"]
        d=t["draw"]
        keys=[d["roots"][k] for k,v in d["scores"]]
        winner=d["roots"][d["chosen"]]
        assert winner not in u["scored"] and len(keys)==u["before"]
        assert set(u["scored"])=={u["prior"],*[k for k in keys if k!=u["prior"]][:2]}
        print(i,j,keys,winner,keys.index(winner)+1,u["chosen"],keys.index(u["chosen"])+1)
        (folder/f"focus-{i}.json").write_text(json.dumps(t,separators=(",",":"))+"\n")
