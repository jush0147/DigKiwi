"""Run the same frozen continuation for every physically distinct first lock."""
import json
import subprocess
import sys
from batch import raw, bins, research, load, verify, store, execute, panel

def run(task):
    name,seed,prefix,_=task
    info=json.loads((raw/f"{name}.json").read_text())
    header,*turns,_=map(json.loads,load(research/info["base_file"]).splitlines())
    root=turns[prefix]
    public={k:root[k] for k in ("rows","deadline","g","cur","q","hold")}
    locks=json.loads(subprocess.check_output([bins/"astra_9l","--opening-locks"],input=json.dumps(public).encode()))
    assert len(set((l["hold"],str(l["cells"])) for l in locks))==len(locks)
    prefix_moves=[r["path"] for r in turns[:prefix]]
    results=[]
    best=None
    for rank,lock in enumerate(locks):
        actions=prefix_moves+[lock["path"]]
        data,cpu=execute([bins/"astra_9l",seed,"9",str(len(actions)),"quick","base","continuation"],
                         json.dumps(actions).encode())
        _,*trace,end=map(json.loads,data.splitlines())
        assert all(trace[prefix][k]==v for k,v in public.items())
        assert trace[prefix]["path"]==lock["path"]
        n=1+end["pieces"]
        # The continuation tool has its own cap after the forced first lock.
        # Apply the common 48-lock cap at the actual puzzle entry instead.
        if n>48:
            trace=trace[:prefix+48]
            end={"status":"cap","cleared":9-json.loads(data.splitlines()[prefix+49])["g"]}
            n=48
        end["pieces"]=n
        replay=b"\n".join(json.dumps(r,separators=(",",":")).encode() for r in [header,*trace,end])+b"\n"
        if end["status"] in ("finish","cap"):verify(replay)
        results.append(dict(rank=rank,**lock,status=end["status"],locks=n,cpu_s=cpu))
        if end["status"]=="finish" and (best is None or n<best[0]):
            best=(n,rank,replay)
    if best:store(raw/f"{name}.best-opening.gz",best[2])
    (raw/f"{name}.openings").write_text(json.dumps(dict(locks=results,best=best[:2] if best else None))+"\n")
    print(name,len(locks),info["base"],best[:2] if best else None,flush=True)

if __name__=="__main__":
    for task in panel():
        if task[0] in sys.argv[2:]:run(task)
