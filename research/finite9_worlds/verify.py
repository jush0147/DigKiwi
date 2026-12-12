"""Audit shared trajectories, trace availability, and deterministic predictions."""
from collections import Counter
from games import run, DATA, ex, json, ARMS
from allocation import audit
from fit_worlds import TRAIN, dataset, fit, ARMS as dimensions


def verify():
    audit()
    run("audit")
    pairs=dataset()
    assert json.loads((DATA/"pairs.json").read_text())==pairs
    for arm,k in dimensions.items():
        weights=fit([r for r in pairs if r["source"]<len(TRAIN)],k)
        assert json.loads((DATA/(arm+".json")).read_text())["world_weights"]==weights
    rows=ex.load(DATA/"games.jsonl.gz")
    for group in zip(*(rows[i::4] for i in range(4)),strict=True):
        assert tuple(g["arm"] for g in group)==ARMS
        for x,y in (group[:2],group[2:]):
            for a,b in zip(x["turns"],y["turns"],strict=True):
                for field in ("before","inputs","after_empty_hold","nodes","lines","dug","added","ordinary_cells_after"):
                    assert a[field]==b[field]
    for arm in ARMS[1:]:
        ds=[t["rerank"] for r in rows if r["arm"]==arm for t in r["turns"] if t.get("rerank")]
        print(arm,len(ds),Counter(sum(x is not None for x in d["world_inputs"][1:]) for d in ds))


if __name__=="__main__":
    verify()
