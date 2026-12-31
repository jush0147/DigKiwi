"""Pair obstruction certificate from native enumeration, without the DP."""
from collections import defaultdict
from itertools import combinations
from codebook import fmt,glob,maximal,ALL,valid
import json

def read(name):
    return map(json.loads,open("target/"+name))

tasks={q[0]:q for q in read("witness-input")}
native={q[0]:q for q in read("native")}
assert len(native)==132
for case in read("replays"):
    name=case["tag"]
    tag,_,u=name.split("-")
    _,steps,word,us,holes,left=tasks[tag]
    _,trace,end=native[name]
    z=trace[len(steps)]
    assert z[0]==100-left and z[1]==9
    assert z[3]+z[4]+"".join(z[5])==word+u
    assert u in us and list(map(int,case["garbage"][z[0]:z[0]+5]))==holes
    assert end[0]==z[0]+5 and len(trace)<=len(steps)+6
    for j,(g,h,p,swap,b,d,v) in enumerate(steps):
        r=trace[j]
        assert r[1]==g and r[2]==b+[0]*(15-len(b))
        assert r[6]==p and r[8]==int(d)
        assert trace[j+1][2]==v+[0]*(15-len(v))
        assert case["garbage"][r[0]]==str(h)

pairs=set("".join(p)for p in combinations("IJLSTZ",2))
first=set()
second=set()
for name,keys,results,_,_ in read("witness-output"):
    _,steps,word,support,holes,left=tasks[name]
    print(name,word,holes,"refill",keys[-1],steps[-1][-1])
    assert support=="IJLOSTZ" or name in ("D","E")
    for depth in [1,2,5]:
        choices=defaultdict(int)
        for path,opts in results:
            chosen=tuple((p,*b)for p,b,w in path[:depth])
            choices[chosen] |= glob((1<<len(opts))-1,"".join(p for p,key in opts))
        blocks=maximal(choices.values())
        forbidden={p for p in pairs if not valid([glob(3,p)],blocks)}
        print(depth,list(map(fmt,blocks)),sorted(forbidden))
        if name in "FGHIK" and depth==1:
            first.update(forbidden)
        if name in "ABC" and depth==2:
            second.update(forbidden)
        if name=="A" and depth==2:
            assert len(blocks)==3 and not any(x&y for x,y in combinations(blocks,2))
assert first==second==pairs
print("first",len(first),"second",len(second),"all pairs of digging pieces")
