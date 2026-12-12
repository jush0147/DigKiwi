"""Post-hoc first divergence on training improvements. No lookahead at scoring time."""
import gzip
import json
import subprocess
from statistics import mean
from play import folder,key,weights
from learn import replay,model


def read(i,arm):
    _,*turns,end = map(json.loads,gzip.open(folder/"train"/f"{i:03}-{arm}.gz"))
    return replay(key(i,False),turns)[1]


def example(s):
    return {k:s[k] for k in ("obs","swap","after_rows","after_g")}


def gaps(pairs,path):
    payload = b"\n".join(json.dumps(example(s)).encode() for pair in pairs for s in pair)
    raw = subprocess.check_output([model.binary,"--nine-features",path],input=payload)
    data = list(map(json.loads,raw.splitlines()))
    assert len(data)==2*len(pairs)
    scores = []
    for (i,options),(j,other) in zip(data[::2],data[1::2]):
        assert options==other and i!=j
        scores.append(options[i][2]-options[j][2])
    return scores


if __name__=="__main__":
    rows = json.loads((folder/"selection.json").read_text())["rows"]
    out,pairs = [],[]
    for row in rows:
        if not row["saved"]:
            continue
        i = row["index"]
        base = read(i,"nine")
        # Use first distinct shortest route in predeclared arm order.
        alt = read(i,row["kept"][0])
        t = next(t for t,(a,b) in enumerate(zip(base,alt)) if example(a)!=example(b))
        assert base[t]["obs"]==alt[t]["obs"]
        out.append(dict(index=i,turn=t+1))
        pairs.append((base[t],alt[t]))
    for arm in ("nine","student"):
        values = gaps(pairs,weights[arm])
        print(arm,sum(v>0 for v in values),mean(values))
        for r,v in zip(out,values):
            r[arm] = v
    print("shift",sum(r["student"]>r["nine"] for r in out))
    (folder/"preference.json").write_text(json.dumps(out,indent=2)+"\n")
