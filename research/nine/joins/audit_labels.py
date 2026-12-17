"""Re-encode each alternative independently as the sole training target."""
from collections import Counter
import gzip
import json
import subprocess
from mine_joins import here,train

games=train.routes()
labels=list(map(json.loads,gzip.open(here/"witnesses.jsonl.gz")))
payload=[]
expected=[]
stats=Counter()
original=set()
novel=set()
real=set()
for g in games:
    for s in g["steps"][:-1]:
        original.add((json.dumps(s["obs"],sort_keys=True),s["swap"],tuple(s["after_rows"])))
for r in labels:
    s=games[r["game"]]["steps"]
    j=r["turn"]-1
    o=s[j]["obs"]
    for a in r["alts"]:
        payload.append(json.dumps(dict(obs=o,swap=a["swap"],after_rows=a["rows"],
                                       after_g=a["g"])).encode())
        expected.append((a["id"],r["count"]))
        # Derive both source actions from the six known pieces, ignoring all
        # subsequent previews. Check source, held kind and depth at the merge.
        def play(swaps):
            hold=o["hold"]
            q=[o["cur"],*o["q"]]
            used=[]
            for swap in swaps:
                p=q.pop(0)
                if swap:
                    hold,p=p,(hold or q.pop(0))
                used.append(p)
            assert len(q)>=3 and hold==s[j+2]["obs"]["hold"]
            assert 6-len(q)==s[j+2]["obs"]["draws"]-o["draws"]
            return used
        demo=play([s[j]["swap"],s[j+1]["swap"]])
        alt=play([path.startswith("[Hold") for path in a["keys"]])
        assert demo==[s[j]["piece"],s[j+1]["piece"]]
        assert sorted(demo)==sorted(alt)
        stats["reversed" if demo!=alt else "same_order"]+=1
        stats["empty_hold" if o["hold"] is None else "held"]+=1
        stats["different_digs" if s[j]["after_g"]!=a["g"] else "same_digs"]+=1
        if s[j]["swap"]!=a["swap"]:
            stats["changed_hold_decision"]+=1
        if s[j]["after_rows"]==a["rows"]:
            stats["same_after_board"]+=1
        if s[j]["after_rows"]==a["rows"] and o["cur"]==o["hold"]:
            stats["identical_first_state"]+=1
        else:
            real.add((r["index"],r["problem"]))
            key=(json.dumps(o,sort_keys=True),a["swap"],tuple(a["rows"]))
            if key not in original:
                novel.add(key)
        if r["turn"]<=4:
            stats["early"]+=1

raw=subprocess.check_output([train.binary,"--nine-features"],input=b"\n".join(payload))
for row,(idx,n) in zip(raw.splitlines(),expected,strict=True):
    chosen,opts=json.loads(row)
    assert chosen==idx and len(opts)==n
stats["nontrivial_steps"]=len(real)
stats["nontrivial_problems"]=len({i for j,i in real})
stats["novel_nontrivial"]=len(novel)
print(stats)
(here/"audit.json").write_text(json.dumps(stats,indent=2)+"\n")
