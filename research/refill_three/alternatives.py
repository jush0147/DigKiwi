"""Do the roots where we found a memory gap win on equal weights?"""
import json
import subprocess
from certificate import paths, unrestricted

def check(word,z):
    start=[3,0,77,[103],word,[4,8,6],"IJLOSTZ"]
    output=subprocess.check_output(["../sixth_preview/target/release/sixth-preview"],
                                   input=json.dumps(start).encode())
    _,_,us,roots,cost=json.loads(output)
    assert not cost['upper']
    scores=[]
    for j,(_,_,_,routes) in enumerate(roots):
        if not routes:continue
        ds=paths(routes,us)
        n=sum(max(map(int.bit_count,unrestricted(d))) for d in ds.values() if d)
        scores.append((n,j))
    print(word,z,[k for k,v in scores if v==z],sorted(scores,reverse=True)[:3],flush=True)

if __name__=='__main__':
    with open('evidence/candidates') as rows:
        hits={(x.split()[5][1:8],int(x.split()[10])) for x in rows if x.startswith('HIT')}
    for word,z in sorted(hits):
        check(word,z)
