"""Follow each frozen legal policy until its first public deterministic finish."""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from batch import raw, out, bins, research, load, verify, execute, store, panel

fields = ("cur","hold","q","g","rows","deadline")
def solve(task):
    name,seed,prefix,source=task
    info=json.loads((raw/f"{name}.json").read_text())
    cache={}
    logs=[]
    for arm in ("formal","visible-base","visible-debt"):
        src=research/info["base_file"] if arm=="formal" else raw/f"{name}.{arm}.gz"
        data=load(src)
        header,*turns,end=map(json.loads,data.splitlines())
        actions=[]
        switched=False
        for i,r in enumerate(turns):
            if i>=prefix and r["hold"] and r["g"]<=6 and set(r["deadline"])=={" "}:
                public={k:r[k] for k in fields}
                key=json.dumps(public,sort_keys=True)
                if key not in cache:
                    reply=subprocess.check_output(["prlimit","--cpu=90:90","--",bins/"known_window","--bounded-finish"],
                                                  input=key.encode())
                    cache[key]=json.loads(reply)
                answer=cache[key]
                logs.append(dict(arm=arm,turn=i,public=public,**answer))
                if answer["route"]:
                    actions.extend(answer["route"]); switched=True;break
            actions.append(r["path"])
        if switched:
            # Reconstruct newly visited states. All moves were fixed above.
            replay,_=execute([bins/"astra_9l",seed,"9",str(len(actions)),"formal","base","continuation"],
                              json.dumps(actions).encode())
            _,*new,last=map(json.loads,replay.splitlines())
            assert len(new)==len(actions) and last["status"]=="finish"
            assert [r["path"] for r in new]==actions
            last["pieces"]=len(actions)-prefix
            data=b"\n".join(json.dumps(r,separators=(",",":")).encode() for r in [header,*new,last])+b"\n"
        verify(data)
        store(raw/f"{name}.{arm}-finish.gz",data)
        last=json.loads(data.splitlines()[-1])
        info[arm+"_finish"]=last["pieces"] if last["status"]=="finish" else last["status"]
    store(raw/f"{name}.queries.gz",("\n".join(map(json.dumps,logs))+"\n").encode())
    (raw/f"{name}.result").write_text(json.dumps(info)+"\n")
    print(name,info["base"],[info[a+"_finish"] for a in ("formal","visible-base","visible-debt")],flush=True)

if __name__=="__main__":
    jobs=panel()
    if sys.argv[2:]: jobs=[t for t in jobs if t[0] in sys.argv[2:]]
    with ThreadPoolExecutor(3) as pool: list(pool.map(solve,jobs))
