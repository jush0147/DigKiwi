"""Post-hoc mechanism check for the only changed game, outside model selection."""
import gzip
import json
from trace import here, solver, replay, run

def load(arm):
    h,*turns,end = map(json.loads,gzip.open(here/"games"/f"01-{arm}.gz"))
    return replay(h["args"][0],turns)

stream,b = load("nine")
q,a = load("mean")
assert stream.startswith(q) and len(a)==13 and len(b)==16
assert a[0]["keys"]==b[0]["keys"] and a[1]["obs"]==b[1]["obs"]
assert a[1]["keys"]!=b[1]["keys"]
s = b[2]["obs"]
assert set(s["deadline"])=={" "}
request = dict(rows=s["rows"],g=s["g"],hold=s["hold"],stream=list(stream[s["draws"]-6:]),
               cap=11,limit=12000000,disable_roof=False)
answer = json.loads(run(["prlimit","--cpu=120:120","--",solver,"--offline-physical"],request))
print(answer,flush=True)
if answer["route"]:
    from trace import game
    run([game,"--replay-finite-route"],dict(seed=json.loads((here/"paired.json").read_text())[1]["seed"],
        shorter=2+len(answer["route"]),prefix=[s["keys"] for s in b[:2]],suffix=answer["route"]))
(here/"follow.json").write_text(json.dumps(dict(query=request,**answer),indent=2)+"\n")
