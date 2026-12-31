"""Optional discovery step. Write incompatible first moves for the other
1,800 bag orders. The theorem rechecks its witnesses without using this file."""
import itertools
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import subprocess

def probe(row):
    _,i,u,roots,_ = json.loads(subprocess.check_output(
        ["target/release/sixth-preview"],input=json.dumps(row).encode()))
    out=[]
    for j,z in enumerate(roots):
        first=defaultdict(lambda:defaultdict(int))
        for path,at,results in z[-1]:
            for xy,m in results:
                first[xy][str(path[0])] |= m
        for xy,plays in first.items():
            masks=set(plays.values())
            allbits=0
            for m in masks:
                allbits |= m
            if allbits not in masks:
                out.append((i,j,xy,sorted(masks)))
    return out

if __name__=="__main__":
    inputs=[[3,i,77,[103],"".join(w),[4,8,6],"IJLOSTZ"]
            for i,w in enumerate(itertools.permutations("OTJSZIL"))
            if "O" not in w[:2] and w[0]<w[1]]
    assert len(inputs)==1800
    with ProcessPoolExecutor(4) as pool:
        for i,j,xy,m in sorted(itertools.chain.from_iterable(pool.map(probe,inputs))):
            print(i,j,xy,m)
