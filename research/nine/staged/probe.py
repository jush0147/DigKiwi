"""Fixed replay timing. Alternate order within source, three workers at most."""
import gzip,json,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

folder=Path(__file__).resolve().parent
def run(i):
    src=gzip.decompress((folder.parent/"handover/raw"/f"{i:02}-R6.gz").read_bytes())
    seed=json.loads(src.splitlines()[0])["args"][0]
    for mode in (("full","staged") if i%2==0 else ("staged","full")):
        args=[Path(sys.argv[1]).resolve()/"zero_local",seed,"R6","probe","batch=0","skip-discarded","reuse=1"]
        if mode=="staged": args.append(mode)
        for j in [None]+{0:[122],6:[44]}.get(i,[]):
            output=subprocess.check_output(["prlimit","--cpu=120:120","--",*args,*([f"focus={j}"] if j!=None else [])],input=src)
            name=f"{i:02}-{mode}"+("-focus" if j!=None else "")
            with (folder/"probes"/(name+".gz")).open("xb") as f:
                f.write(gzip.compress(output,mtime=0))
        print(i,mode,flush=True)

if __name__=="__main__":
    (folder/"probes").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(run,range(8)))
