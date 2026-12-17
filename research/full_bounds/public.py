"""Plan nine rows with a hypothetical repeated first bag. Never pass real hidden draws."""
import gzip
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from bounds import out, binary, panel

def plan(obs):
    bag = [obs["cur"], *obs["q"]]
    assert len(set(bag)) == 6 and obs["hold"] is None
    bag += sorted(set("IOTSZJL") - set(bag))
    request = dict(rows=obs["rows"],g=9,hold=None,stream=bag*3)
    tests = []
    for cap in range(9,16):
        result = json.loads(subprocess.check_output([binary,"--offline-physical"],
                            input=json.dumps(dict(request,cap=cap)).encode()))
        tests.append(result)
        if result["route"] or result["tests"][0][1]=="UNKNOWN":
            break
    return tests

def play(i):
    with gzip.open(panel.parent/"dev"/f"{i:03}-base.gz") as f:
        header, first, *rest, end = map(json.loads,f)
    public = {k:first[k] for k in ("cur","q","hold","rows")}
    tests = plan(public)
    # Only execute locks whose source is already determined at the opening.
    # Hold may take the second source at lock one, hence six safe locks.
    prefix = (tests[-1]["route"] or [])[:6]
    game = binary.parent/"astra_9l"
    raw = subprocess.check_output([game,header["args"][0],"9",str(len(prefix)),"quick","base","fork9"],
                                  input=json.dumps(prefix).encode())
    subprocess.run([game,"--replay"],input=raw,check=True)
    (out/f"dev-{i:02}.gz").write_bytes(gzip.compress(raw,mtime=0))
    return dict(index=i,base=end["pieces"],tests=tests,prefix=prefix,
                pieces=json.loads(raw.splitlines()[-1])["pieces"])

with ThreadPoolExecutor(3) as pool, (out/"public.jsonl").open("w") as f:
    for r in pool.map(play,range(12)):
        print(json.dumps(r),file=f,flush=True)
