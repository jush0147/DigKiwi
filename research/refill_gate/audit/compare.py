"""Match rows in published order. Keep the study cohorts separate."""
from collections import Counter
import json

def summary(name, items):
    counts=Counter()
    for ((drop,v2,air,free,static),(d,s)),board in items:
        assert static <= v2 <= drop and free <= air <= v2
        assert not d or s
        for mode,number in zip(("drop","v2","air","free","static"),(drop,v2,air,free,static)):
            counts[mode+str(number)]+=1
        counts.update(dict(
            n=1,decided=int((drop<=3)==(static<=3)),
            missed_by_drop=int(drop>3 and v2<=3),false_static=int(static<=3 and v2>3),
            air_better=int(air<v2),free_better=int(free<air),
            bare_drop=int(d),bare_static=int(s),requires_assist=int(free<=3 and not s),
            lost_to_six=int(d and v2>3),projected_not_free=int(d and free>3),
            safe_height=int(len(board[0])<=4)))
        if len(board[0])<=4 and d:
            assert free<=3
    print(name,sorted(counts.items()))

rows=[line.split() for line in open("target/order_boards")]
assert len(rows)==2055
parts=[list(map(int,line.split())) for line in open("target/order_parts") if line.startswith("2 ")]
answers=list(map(json.loads,open("target/audit-out")))
states=list(map(json.loads,open("target/op")))
other=Counter()
mismatch=[]
old={}
with open("target/pairs","w") as f:
    for i,(case,ref,(ans,bare),state) in enumerate(zip(rows,parts,answers,states,strict=True)):
        _,_,_,used,game,lock,*_=case
        _,index,geo,order,actual,player=ref
        assert index==int(game) and int(used.split(",")[1])==player
        drop,v2,air,free,static=ans
        assert actual>=2
        old[int(game),int(lock)]=(ans,bare,state)
        print(i,game,lock,geo,order,actual,*ans,*map(int,bare),file=f)
        if v2!=min(4,actual):
            mismatch.append((i,game,lock,actual,ans))
        other["order_lower_reject"]+=int(order>3)
        other["static_more"]+=int(order<=3 and static>3)
        other["order_more"]+=int(order>3 and static<=3)
print("mismatch",len(mismatch),mismatch[:6],"lower bounds",sorted(other.items()))
summary("#379",zip(answers,states,strict=True))

groups={"all":[], "in #379":[], "outside #379":[]}
seen=set()
with open("target/back","w") as f:
    for key,state,response in zip(open("target/arrivals"),map(json.loads,open("target/refills")),
                                  map(json.loads,open("target/returns")),strict=True):
        game,k,before,shared=map(int,key.split())
        assert (game,k) not in seen
        seen.add((game,k))
        ans,bare=response
        print(game,k,before,shared,*ans,*map(int,bare),file=f)
        if shared:
            assert old[game,k]==(ans,bare,state)
        groups["all"].append((response,state))
        groups["in #379" if shared else "outside #379"].append((response,state))
for key,items in groups.items():
    summary("refill "+key,items)
assert not mismatch and len(seen)==2212
