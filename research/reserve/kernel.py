"""Count the empty-cap anchor obstruction under the ideal rounded-hole kernel."""
from collections import defaultdict
import json
from pathlib import Path
import sys


def exact(n=100):
    # e = 0 interior, 1 edge. a,b count distinct edges and interiors used
    # since the latest mandatory bottom-row change. No immediate repeat.
    state={(1,0,1,0,0):2,(0,1,0,0,0):16}
    den=18
    out={}
    for t in range(1,n+1):
        assert sum(state.values())==den
        if t in (4,9,20,50,n):
            hist=[0]*((t-1)//2+1)
            costs=[0]*len(hist)
            for (_,_,_,z,c),m in state.items():
                hist[z]+=m
                costs[c]+=m
            out[t]=dict(states=len(state),denominator=str(den),floor_mass=list(map(str,hist)),
                        prep_mass=list(map(str,costs)),mean_floor=sum(j*m for j,m in enumerate(hist))/den,
                        no_prep=costs[0]/den,over15=sum(costs[16:])/den,over56=sum(costs[57:])/den)
        if t==n:
            break
        nxt=defaultdict(int)
        for (a,b,e,z,c),mass in state.items():
            # All probabilities at this step divide 16*17.
            w=mass*(17-e)
            if a<2:
                nxt[a+1,b,1,z,c]+=(2-a)*w
            if b<8:
                nxt[a,b+1,0,z,c]+=2*(8-b)*w
            new=max(c,(10*(z+1)-3*t+3)//4)
            if a>e:
                nxt[1,0,1,z+1,new]+=(a-e)*w
            if b>1-e:
                nxt[0,1,0,z+1,new]+=2*(b-1+e)*w
        state=nxt
        den*=272
    return out


if __name__=='__main__':
    out=exact()
    for n,row in out.items():
        print(n,{k:row[k] for k in ('states','mean_floor','no_prep','over15','over56')})
    (Path(sys.argv[1])/'kernel.json').write_text(json.dumps(out,indent=2)+'\n')
