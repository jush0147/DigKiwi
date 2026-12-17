"""Recheck archived cropped-board actions on both real and shortened stacks."""
import gzip,json,subprocess,sys
from pathlib import Path

folder = Path(__file__).resolve().parent
records = []
for p in sorted((folder.parent/"rolling/raw").glob("*-L?.gz")):
    game = list(map(json.loads,gzip.open(p)))
    raw = subprocess.check_output([Path(sys.argv[1])/"zero_local","audit"],
                                  input=json.dumps(dict(game=game)).encode())
    for t,x in zip(game[1:-1],map(json.loads,raw.splitlines()),strict=True):
        if "motion" in x:
            trace = x["motion"]
            records.append(dict(file=p.name,lock=t["turn"]+1,cut=t["cut"],motion=trace))
            print(p.name,t["turn"]+1,t["cut"],trace)
assert len(records)==7
(folder/"motion.json").write_text(json.dumps(records,indent=2)+"\n")
