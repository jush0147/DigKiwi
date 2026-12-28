"""All ordinary boards after six D out of an empty field, grouped by last hole."""
from collections import defaultdict
import lzma

P='IJLSTZ'
def beginnings():
    moves=defaultdict(list)
    with lzma.open('../dig_languages/evidence/table.xz','rt') as f:
        for line in f:
            u,b,j,*z=map(int,line.split())
            for x,v,r in zip(z[::3],z[1::3],z[2::3]):
                if r:moves[u,b].append((j,x,v))
    states={(0,0,-1):('','')}
    for t in range(6):
        nex={}
        for (u,b,h),(word,holes) in states.items():
            for j,x,v in moves[u,b]:
                if x!=h:nex.setdefault((u|1<<j,v,x),(word+P[j],holes+str(x)))
        states=nex
    return {(b,h):item for (u,b,h),item in states.items()}

if __name__=='__main__':
    data=beginnings()
    avail=defaultdict(int)
    with open('target/prefix','w') as f:
        for (b,h),(w,z) in sorted(data.items()):
            print(b,h,w,z,file=f)
            avail[b]|=1<<h
    with open('target/start','w') as f:
        for b,m in sorted(avail.items()):
            print(b,m,file=f)
    print(len(data),'reachable (board,last) and',len(avail),'boards')
