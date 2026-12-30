"""Read only the actual refill transition and the two observed decision states."""
import gzip
import json
import subprocess
from collections import Counter

SHA = "f898e2bc54ab4acbfcb910078d1b4598eff51830"
counts = Counter()

def view(o):
    g = o["garbage_rows"]
    b = o["rows"][g:]
    while b and not b[-1]:
        b.pop()
    gaps = [1023 ^ x for x in o["rows"][:g][::-1]]
    assert all(x.bit_count() == 1 for x in gaps)
    holes = [x.bit_length() - 1 for x in gaps]
    assert all(x!=y for x,y in zip(holes,holes[1:]))
    return [b, (o["hold"] or "-")+o["current"]+"".join(o["next"]), holes]

if __name__=="__main__":
    with open("target/states","w") as out:
        for game in range(64):
            raw = subprocess.check_output(["git", "show", f"{SHA}:research/visible_cost/blind/{game:02d}.jsonl.gz"])
            plays = [x for x in map(json.loads,gzip.decompress(raw).splitlines()) if x.get("decision",{}).get("action")=="play"]
            for a,b in zip(plays, plays[1:]):
                p, q = a["observation"], b["observation"]
                g = p["garbage_rows"]
                if g>=9 or q["garbage_rows"]!=9:
                    continue
                assert p["locked"]+1==q["locked"] and p["remaining"]==q["remaining"]>=9
                counts["all"]+=1
                if not q["hold"]:
                    counts["empty_after"]+=1
                    continue
                counts["after"]+=1
                if p["hold"]:
                    counts[g]+=1
                else:
                    counts["empty_before_only"]+=1
                pre,post = view(p),view(q)
                assert pre[2] == post[2][:g]
                assert len(pre[0])<=6 and len(post[0])<=6
                print(json.dumps([game,q["locked"],q["remaining"],pre,post],separators=(",",":")),file=out)
    print(counts)
