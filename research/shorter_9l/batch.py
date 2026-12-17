"""A fixed collection of full finite 9L entries, with a fresh clean-start stratum."""
import csv
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent
research = out.parent
raw = out / "raw"
bins = Path(sys.argv[1]).resolve()
raw.mkdir(exist_ok=True)

def execute(args, stdin=b"", cap=240):
    with tempfile.TemporaryFile() as src, tempfile.TemporaryFile() as dst:
        src.write(stdin)
        src.seek(0)
        with subprocess.Popen(["prlimit", f"--cpu={cap}:{cap}", "--", *args], stdin=src, stdout=dst) as proc:
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            if proc.returncode:
                raise RuntimeError((args, proc.returncode))
        dst.seek(0)
        return dst.read(), round(usage.ru_utime + usage.ru_stime, 3)

def load(path):
    return gzip.decompress(path.read_bytes())

def store(path,data):
    path.write_bytes(gzip.compress(data,mtime=0))

def verify(data):
    end=json.loads(data.splitlines()[-1])
    flag={"finish":"--replay","cap":"--replay-cap"}[end["status"]]
    subprocess.run([bins/"astra_9l",flag],input=data,check=True)
    return end

def panel():
    tasks=[]
    for i in range(16):
        seed=int.from_bytes(hashlib.sha256(f"digkiwi/full-9l-baseline/v1/{i}".encode()).digest()[:8],"big")
        tasks.append((f"fresh-{i:02}",str(seed),0,None))
    sources=sorted((research/"astra_9l/raw").glob("formal-debt-*-base.jsonl.gz"))
    sources+=sorted((research/"ceiling_proof").glob("validation-*-bc4.jsonl.gz"))
    sources+=sorted((research/"bc4_challenge").glob("?-base.jsonl.gz"))
    sources+=[research/"one_route/new1-base.jsonl.gz"]
    seen={t[1] for t in tasks}
    for source in sources:
        args=json.loads(gzip.open(source).readline())["args"]
        assert args[1]=="9" and args[3:]==["formal","base"]
        if args[0] in seen: continue
        seen.add(args[0])
        tasks.append((source.name.split(".")[0],args[0],int(args[2]),source))
    return tasks

def run(task):
    name,seed,prefix,source=task
    costs={}
    if source is None:
        base,costs["base"]=execute([bins/"astra_9l",seed,"9",str(prefix),"formal","base"])
        store(raw/f"{name}.base.gz",base)
    else:
        base=load(source)
    be=verify(base)
    assert be["status"]=="finish"
    start=json.loads(base.splitlines()[1+prefix])
    assert start["g"]==start["remaining"]==9
    result={"case":name,"seed":seed,"prefix":prefix,"base":be["pieces"],
            "base_file":str((source or raw/f"{name}.base.gz").relative_to(research)),"base_cpu":costs.get("base","")}
    for arm in ("base","debt"):
        data,cpu=execute([bins/"astra_9l",seed,"9",str(prefix),"visible",arm])
        ce=verify(data)
        other=json.loads(data.splitlines()[1+prefix])
        assert all(start[k]==other[k] for k in ("cur","hold","q","g","rows","deadline","mask","draws"))
        result["visible_"+arm]=ce["pieces"] if ce["status"]=="finish" else ce["status"]
        result["cpu_"+arm]=cpu
        store(raw/f"{name}.visible-{arm}.gz",data)
    (raw/f"{name}.json").write_text(json.dumps(result)+"\n")
    print(name,be["pieces"],result["visible_base"],result["visible_debt"],flush=True)

if __name__=="__main__":
    tasks=panel()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run, tasks))
