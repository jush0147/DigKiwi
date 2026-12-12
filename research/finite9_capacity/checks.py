"""Check the deployed separator, first switch, and outcome accounting."""
import numpy as np
from repeat import DATA,TRAIN,ex,json
from games import games
from audit_repeat import summary

games("audit")
summary()
head=json.loads((DATA/"linear.json").read_text())
assert head["max_switches"]==1
for pair in TRAIN.values():
    cost=np.dot(head["weights"]+head["future_weights"],pair["delta_features"])
    assert abs(cost)>=0.99999 and bool(cost < -head["intervention_margin"])==pair["positive"]
rows=ex.load(DATA/"games.jsonl.gz")
switches=[]
for a,b in zip(rows[::2],rows[1::2],strict=True):
    first=next((i for i,t in enumerate(b["turns"]) if (t.get("rerank") or {}).get("chosen_rank")),None)
    for x,y in zip(a["turns"][:first],b["turns"][:first],strict=True):
        assert x["before"]==y["before"] and x["inputs"]==y["inputs"]
    if first is not None:
        x,y=a["turns"][first],b["turns"][first]
        assert x["before"]==y["before"] and x["inputs"]!=y["inputs"]
    switches.append(dict(seed=a["seed"],first=None if first is None else first+1,
                         delta=ex.objective(b)-ex.objective(a),
                         comparisons=sum(len(t["rerank"]["predicted_deltas"])-1 for t in b["turns"] if t.get("rerank"))))
ex.save(DATA/"switches.json",switches)
print("First-switch replay checked:",len(switches))
