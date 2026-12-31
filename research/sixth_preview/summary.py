import json
from fractions import Fraction as F
from collections import Counter
from statistics import mean

def load(path):
    return map(json.loads,open("target/"+path))

profiles=list(load("profiles"))
for g in [3,4,0]:
    sample=[x for x in profiles if not g or x["g"]==g]
    print("old",g,"positions",len(sample),"games",len(set(x["a"]for x in sample)),
          "solvable games",len(set(x["a"]for x in sample if x["V"])))
    for key in ["t","V","H","U","J","direct","early","late","noZ","noC","hist"]:
        print(key,sum(x[key]for x in sample),sum(x[key]>0 for x in sample),
              sum(x[key]>x["V"] for x in sample),sum(x[key]<x["V"] for x in sample),
              "%.6f"%mean(F(x[key],x["t"])for x in sample))
    for k in ["delay","seam"]:
        print(k,"counts",list(map(sum,zip(*(x[k]for x in sample)))),
              "losses",[sum(q<x["V"]for q,x in zip(col,sample))for col in zip(*(x[k]for x in sample))])
    print("gap both timings",sum(x["V"]>max(x["early"],x["late"])for x in sample))
    print("gap both clear types",sum(x["V"]>max(x["noC"],x["noZ"])for x in sample))
    print("interaction",sorted(Counter(x["I"] for x in sample).items()))
for v in profiles:
    if v["delay"][-1]!=v["V"] or v["I"]:
        print("case",*[v[k] for k in ("a","k","t","V","U","H","J","delay","seam","zstar")])

one=set()
for p,(a,k,ws,u,rows)in zip(profiles,load("matrix"),strict=True):
    assert (a,k)==(p["a"],p["k"])
    assert p["t"]==len(ws)*len(u)
    full=[int(z[0],16) for z in rows]
    assert max(x.bit_count()for x in full)==p["V"]
    # Independent per-world table, distinct from the packed score computation.
    oracle=0
    H=0
    U=[Counter() for _ in u]
    for j,xy in enumerate(ws):
        counts=Counter()
        for i,_ in enumerate(u):
            wins=[idx for idx,mask in enumerate(full) if (mask>>(j*len(u)+i))&1]
            if wins:
                oracle+=1
            counts.update(wins)
            U[i].update(wins)
        H+=max(counts.values(),default=0)
    assert (oracle,H,sum(max(d.values(),default=0) for d in U))==(p["J"],p["H"],p["U"])
    if len(u)==1:
        one.add((a,k))
assert len(one)==33
print("singletons",len(one))

slices=[open("target/check."+str(i))for i in range(4)] if __import__("sys").argv[1:] else []
if slices:
    for j,row in enumerate(load("routes")):
        other=json.loads(next(slices[j%4]))
        assert row[:-1]==other[:-1]
    assert all(not f.readline() for f in slices)
