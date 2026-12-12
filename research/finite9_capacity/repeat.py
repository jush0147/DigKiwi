"""Repeat all 18 route decisions in the frozen training set without screening."""
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
sys.path.insert(0, str(HERE.parent / "finite9_routes"))
import mine
from mine import ex

TRAIN = json.loads((mine.DATA/"training.json").read_text())
OFFSET = 4100
WORLDS = 8


def repeat(scratch):
    sources = {s:c for s,c in mine.cases().items() if str(s) in TRAIN}
    assert len(sources)==18
    archive = DATA/"repeat.jsonl.gz"
    mine.N = WORLDS
    ex.PLAN["budget"]["pair"] = {"cpu":65,"wall":160}
    if scratch!="audit":
        folder=Path(scratch)
        folder.mkdir(parents=True,exist_ok=True)
        def worker(s):
            c = sources[s]
            dest = folder/f"{s}.json"
            if not dest.exists():
                r = ex.call("pair",["--9l-route-pair",c["task"],s,"actual",c["lock"],WORLDS,c["model"],OFFSET])
                mine.check(r,c,OFFSET)
                ex.save(dest,r)
        ex.execute(sorted(sources),worker,4)
        with gzip.open(archive,"wt") as f:
            for s in sorted(sources):
                print(json.dumps(json.loads((folder/f"{s}.json").read_text()),separators=(",",":")),file=f)
    old = {f["suffix_seed"] for phase in ["screen","confirm"]
           for r in ex.load(mine.DATA/(phase+".jsonl.gz")) for f in r["labels"][0]["rollouts"]}
    rows = ex.load(archive)
    results = {}
    for r,s in zip(rows,sorted(sources),strict=True):
        mine.check(r,sources[s],OFFSET)
        a,b = r["labels"]
        assert [a["inputs"],b["inputs"]]==TRAIN[str(s)]["actions"]
        assert [y-x for x,y in zip(a["features"]+a["future_features"],b["features"]+b["future_features"],strict=True)]==TRAIN[str(s)]["delta_features"]
        for fork in a["rollouts"]:
            seed=fork["suffix_seed"]
            assert seed is not None and seed not in old
            old.add(seed)
        results[str(s)]=[y-x for x,y in zip(a["costs"],b["costs"],strict=True)]
    return results


if __name__=="__main__":
    print(repeat(sys.argv[1]))
