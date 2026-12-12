"""Cross-check stored bounds, archived counts and successful physical alternatives."""
import csv, gzip, json
from collections import Counter
from pathlib import Path

folder = Path(__file__).resolve().parent
def load(name):
    return {(r["file"],r["g"]):r for r in map(json.loads,gzip.open(folder/(name+".jsonl.gz")))}

entries,extended,physical,openings = map(load,["entries","extended","physical","openings"])
assert (len(entries),len(extended),len(openings))==(1440,720,96)
assert physical.keys()=={k for k,r in extended.items() if r["lower"]<r["witness"]}
for data in (entries,extended,openings):
    for k,r in data.items():
        assert r["g"]<=r["lower"]<=r["witness"]
        excluded = [cap for cap,verdict,_ in r["tests"] if verdict=="PROVED-UNSAT"]
        assert excluded==list(range(r["g"],r["lower"]))
for k,r in extended.items():
    assert r["lower"]>=entries[k]["lower"] and r["witness"]==entries[k]["witness"]
    if k in physical:
        p = physical[k]
        cap,status,*_ = p["tests"][0]
        assert cap==r["witness"]-1 and r["turn"]==p["turn"]
        assert (status=="FOUND")==bool(p["route"])
        if p["route"]:
            assert r["lower"]<=len(p["route"])<=cap
games = list(csv.DictReader((folder/"games.csv").open()))
assert len(games)==96 and len({x["seed"] for x in games})==8
scores = {}
for x in games:
    i,g,a = int(x["i"]),int(x["g"]),x["arm"]
    r = openings[f"{i:02}-{g}-{a}.gz",g]
    assert r["witness"]==int(x["pieces"]) and x["status"]=="finish"
    scores[i,g,a]=r["witness"]
for i,g,a in scores:
    assert openings[f"{i:02}-{g}-{a}.gz",g]["lower"]<=min(scores[i,g,b] for b in ("base","deep"))
print(Counter(scores[i,g,"deep"]-v for (i,g,a),v in scores.items() if a=="base"))
