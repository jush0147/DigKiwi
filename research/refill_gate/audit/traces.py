"""Read the board and counts, Hold, Current, two previews and two visible holes."""
from collections import Counter
import json
import gzip
import subprocess

SHA = "f898e2bc54ab4acbfcb910078d1b4598eff51830"
def read(game):
    path=f"research/visible_cost/blind/{game:02d}.jsonl.gz"
    data=gzip.decompress(subprocess.check_output(["git","show",SHA+":"+path]))
    return [r["observation"] for r in map(json.loads,data.splitlines())
            if r.get("decision",{}).get("action")=="play"]

def make(o):
    g=o["garbage_rows"]
    b=o["rows"][g:]
    while b and b[-1]==0:
        b.pop()
    h=[1023^x for x in o["rows"][:g][::-1][:2]]
    assert len(h)==2 and all(x.bit_count()==1 for x in h)
    return [b,g,o["hold"]+o["current"]+"".join(o["next"][:2]),
            *(x.bit_length()-1 for x in h),o["remaining"]]

obs={}
events=[]
counts=Counter()
for game in range(64):
    play=read(game)
    prev=None
    for o in play:
        k=o["locked"]
        obs[game,k]=o
        if prev and prev["garbage_rows"]<9 and o["garbage_rows"]==9:
            assert prev["locked"]==k-1 and prev["remaining"]==o["remaining"]
            counts["all"]+=1
            if o["hold"] is None:
                counts["empty hold"]+=1
            else:
                events.append((game,k,prev["garbage_rows"],make(o)))
        prev=o

with open("target/op","w") as out,open("target/overlap","w") as ov:
    old=set()
    for row in open("target/order_boards"):
        a,u,h,_,game,k,*_=row.split()
        key=int(game),int(k)
        assert key not in old
        old.add(key)
        b,g,w,t,q,left=make(obs[key])
        assert [b or [0],w,t,q]==[list(map(int,a.split("/"))),u[:4],int(h[0]),int(h[1])]
        print(json.dumps([b,g,w,t,q,left]),file=out)
        print(*key,g,file=ov)
with open("target/refills","w") as out,open("target/arrivals","w") as keys:
    for game,k,before,item in events:
        print(json.dumps(item),file=out)
        print(game,k,before,int((game,k) in old),file=keys)
        counts["in #379"]+=int((game,k) in old)
print("observations",len(obs),"checked",len(old),"returns",dict(counts),
      "nonempty",len(events),"games",len({e[0] for e in events}))
