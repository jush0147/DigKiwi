"""Audit archived outputs, rejecting incorrect state, action or bag metadata."""
from run import here,folder,cases,run,same,history,check_bags,gzip,json,csv
import subprocess
from run import binary

def reject(fn):
    try:fn()
    except AssertionError:return
    raise AssertionError("invalid record accepted")

table={c[0]:c for near in [False,True] for c in cases(near)}
assert len(table)==59
seen=set()
for file in ("observed","future","near"):
    with (here/f"{file}.csv").open() as f:
        for r in csv.DictReader(f):
            tag=r["tag"]
            i,j=int(r["pick"]),int(r["j"])
            case=table[tag]
            archive=here/"raw"/f"{tag}-{i}-{j}.gz"
            assert archive.exists() and archive not in seen
            seen.add(archive)
            recomputed=run((case,i,j))
            for key,value in recomputed.items():
                assert (str(value) if value is not None else "")==r[key]
assert seen==set((here/"raw").glob("*.gz"))
assert len(seen)==96
t=table["extra"][2][5]
for key in ("hold","mask","draws","cur","q","rows","deadline","remaining"):
    assert not same(t,dict(t,**{key:"INVALID"}))
reject(lambda: check_bags("IOTSZJI"))
reject(lambda: list(history([dict(table["extra"][2][0],mask=0)])))
plain=json.loads(subprocess.check_output([binary,"--opening-locks"],input=json.dumps(t).encode()))
indexed=json.loads(subprocess.check_output([binary,"--opening-locks"],input=json.dumps(dict(t,ids=True)).encode()))
assert {v["id"] for v in indexed} >= {28,40}
assert plain==[{k:v for k,v in entry.items() if k!="id"} for entry in indexed]
print("Replay, table checks, negative controls and optional landing IDs passed.")
