"""Independent bookkeeping, replay and bag checks. Run after paired.py."""
import gzip
import json
import random
from collections import Counter
from trace import data, here, read, replay, run, game

final = json.loads((here/"final.json").read_text())
ranking = json.loads((here/"ranking.json").read_text())
bounds = {r["index"]:r for r in json.loads((data/"bounds.json").read_text())}
assert len(final)==len(set(r["index"] for r in final))==14
for r,a in zip(final,ranking,strict=True):
    i = r["index"]
    seed, source, base = read(i,"nine")
    assert seed == r["seed"] and a["index"]==i
    assert bounds[i]["lower"] == r["target"] == bounds[i]["pieces"]
    lo,hi = r["first_loss"]
    assert lo==hi==a["audited_turn"]
    checks = r["checks"] + r.get("retry",[])
    assert any(c["prefix"]==hi and c["tests"][0][1]=="PROVED-UNSAT" for c in checks)
    if lo>r["divergence"]:
        assert any(c["prefix"]==lo-1 and c["route"] for c in checks)
    for c in checks:
        t,q = c["prefix"],c["query"]
        obs = base[t]["obs"]
        assert all(q[k]==obs[k] for k in ("rows","g","hold"))
        assert "".join(q["stream"])==source[obs["draws"]-6:]
        assert q["cap"]==r["target"]-t==c["tests"][0][0]
        if c["route"]:
            run([game,"--replay-finite-route"], dict(seed=seed,shorter=r["target"],
                prefix=[s["keys"] for s in base[:t]],suffix=c["route"]))
print("first loss",Counter(r["audited_turn"] for r in ranking))
print("rank",Counter(r["witness"]["final_rank"] for r in ranking))

rows = json.loads((here/"paired.json").read_text())
assert len(rows) == len(set(r["seed"] for r in rows)) == 16
diff = []
for r in rows:
    sources, games = [], []
    for arm in ("nine","mean"):
        raw = gzip.decompress((here/"games"/f'{r["index"]:02}-{arm}.gz').read_bytes())
        meta,*turns,end = map(json.loads,raw.splitlines())
        assert meta["args"][0]==r["seed"]
        assert all(r[arm][k]==v for k,v in end.items())
        assert end["status"]=="finish"
        stream,steps = replay(r["seed"],turns)
        sources.append(stream)
        games.append(steps)
    assert max(sources,key=len).startswith(min(sources,key=len))
    for a,b in zip(*games):
        assert a["obs"]==b["obs"]
        if a["keys"]!=b["keys"]:
            break
    diff.append(r["mean"]["score"]-r["nine"]["score"])
print("delta",diff)
rng = random.Random(22816)
means = sorted(sum(rng.choices(diff,k=16))/16 for _ in range(20000))
print("paired 95%", means[499],means[19499])
