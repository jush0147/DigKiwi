"""Use only the public pre-Z observations as solver inputs."""
import json
from collections import Counter
from itertools import permutations

def save(group,rows):
    with open("target/"+group,"w") as f:
        for row in rows:
            print(json.dumps(row,separators=(",",":")),file=f)

hist = Counter()
cross,rest = [],[]
for game,k,remaining,(b,w,h),_ in map(json.loads,open("target/all")):
    if w[0]=="-":
        continue
    assert len(w)==7 and 3<=len(h)<=8 and len(b)<=6
    n=(k-1)%7
    seen=w[7-n:]
    assert len(set(seen))==n
    support="".join(p for p in "IJLOSTZ" if p not in seen)
    hist[len(h),len(support)]+=1
    row=[game,k,remaining,b,w,h,support]
    if len(h)<5:
        assert len(b)<=4
        cross.append(row)
    else:
        rest.append(row)
assert len(cross)==282 and len(rest)==1918
save("input",cross)
save("rest",rest)
save("unrestricted",[x[:-1]+["IJLOSTZ"] for x in cross])
seed,=[r for r in cross if r[:2]==[3,43]]
a,k,left,b,w,h,u=seed
assert w=="OTJSZIL" and u=="IJLOSTZ"
save("shuffle",[[a,n,left,b,w[0]+"".join(cards),h,u]
                for n,cards in enumerate(permutations(w[1:]))])
print(sorted(hist.items()))

# Hand-picked witnesses after a search over alternative legal bag orders.
letters=["".join(v) for v in permutations("OTJSZIL")]
def derived(index):
    m=abs(index)
    w=letters[m]
    if index<0:
        return [3,m,77,[920],w.translate(str.maketrans("JLSZ","LJZS")),[5,1,3],u]
    return [3,m,77,[103],w,[4,8,6],u]
save("extra",map(derived,[-24,1111,1664,-1664,2127,-2127]))
