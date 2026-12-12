"""Recover legal shortlist features at archived proposal observations."""
from mine import DATA, HERE, ex
import sys
import json
import gzip
from pathlib import Path


def archive(name,phase):
    return ex.load(HERE.parent/("finite9_"+name)/"data"/(phase+".jsonl.gz"))


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    positions = {r["seed"]:r for r in archive("proposal_sampling","test")}
    def get(seed):
        r = positions[seed]
        file = out/f"{seed}.json"
        if not file.exists():
            a = ex.call("pair",["--9l-label-context",r["task"],seed,"actual",r["lock"],1])
            assert a["observation"] == r["observation"]
            assert a["labels"][0]["inputs"] == r["labels"][0]["inputs"]
            ex.save(file,a)
    ex.execute(positions,get,2)
    with gzip.open(DATA/"features.jsonl.gz","wt") as f:
        for s in sorted(positions):
            print(json.dumps(json.loads((out/f"{s}.json").read_text()),separators=(",",":")),file=f)
