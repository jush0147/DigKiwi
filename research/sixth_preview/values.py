"""Read successful route supports. No move solver or access to hidden tails."""
import json
from collections import defaultdict, Counter
from functools import reduce
from operator import or_

def worlds(holes):
    if len(holes)==4:
        return [10*holes[3]+y for y in range(10) if y!=holes[3]]
    return [10*x+y for x in range(10) if x!=holes[2] for y in range(10) if y!=x]


def union(xs):
    return reduce(or_,xs,0)


def best(xs):
    return max((x.bit_count() for x in xs),default=0)


def split(xs,blocks):
    a=list(xs)
    return sum(max(((x&block).bit_count() for x in a),default=0) for block in blocks)


def masks(root,n,ws,g):
    # Columns are pieces. Rows are two-digit final hole pairs.
    direct=early=late=zonly=conly=0
    prefix=[defaultdict(int) for _ in range(6)]
    seam=defaultdict(int)
    raw=[]
    for route,at,support in root[-1]:
        path=tuple((p,*b) for p,b in route)
        assert len(path)==5
        valid=union(m << (ws.index(xy)*n) for xy,m in support)
        assert valid and all(1<=m<1<<n for xy,m in support)
        for j in range(6):
            prefix[j][path[:j]] |= valid
        cut=g+int(at<g)
        seam[path[:cut]] |= valid
        if at==5:
            direct |= valid
        else:
            pre=root[2] if not at else route[at-1][1]
            diff=sum(x.bit_count() for x in route[at][1])-sum(x.bit_count() for x in pre)
            assert (4-diff)%10==0 and diff<=4
            if diff==4:
                zonly |= valid
            else:
                conly |= valid
            if at<g:
                early |= valid
            else:
                late |= valid
        raw.append((path,valid))
    full=prefix[0].get((),0)
    assert full==direct|early|late==direct|zonly|conly
    return full,direct,early|direct,late|direct,zonly|direct,conly|direct,prefix,seam,raw


def evaluate(data,row,prev):
    a,k,left,b,w,hs,u=data
    g=len(hs)
    n=len(u)
    assert [a,k,u]==row[:3] and not row[-1]["upper"]
    assert [a,k,g]==prev[:3]
    ws=worlds(hs)
    total=n*len(ws)
    H=[((1<<n)-1)<<j*n for j in range(len(ws))]
    U=[sum(1<<(j*n+i) for j in range(len(ws))) for i in range(n)]
    mat=[]
    history=None
    check=[]
    for p,q,boards,idx,ans,cost in prev[-1]:
        for i,b0 in enumerate(boards):
            if idx==i:
                history=len(check)
            direct=union(H[ws.index(int(z[-2:]))] for z,m in ans
                         if len(z)==5 and int(m,16)>>i&1)
            check.append(([p,q,b0],direct))
    assert history is not None and len(check)==len(row[3])
    delays=[0]*6
    seam=[0]*3
    for j,z in enumerate(row[3]):
        full,d,e,l,zo,co,prefix,handoff,_=masks(z,n,ws,g)
        assert check[j]==(z[:3],d)
        delay=[split(p.values(),H) for p in prefix]
        old=[split(handoff.values(),U),split(handoff.values(),H),best(handoff.values())]
        delays=list(map(max,delays,delay))
        seam=list(map(max,seam,old))
        mat.append([full,d,e,l,zo,co,delay,old])
    A=[z[0]for z in mat]
    alls=union(A)
    first=A.index(max(A,key=int.bit_count))
    v=best(A)
    u0=split(A,U)
    h0=split(A,H)
    joint=alls.bit_count()
    assert v==delays[0] and sorted(delays,reverse=True)==delays
    assert v>=max(seam)>=seam[-1] and v<=min(u0,h0)<=max(u0,h0)<=joint
    assert n>1 or (u0==v and h0==joint and delays[-1]==v)
    profiles=dict(a=a,k=k,g=g,n=n,t=total,z=len(A),live=sum(bool(x) for x in A),
                  V=v,U=u0,H=h0,J=joint,I=joint+v-u0-h0,
                  direct=best(x[1]for x in mat),early=best(x[2]for x in mat),
                  late=best(x[3]for x in mat),noC=best(x[4]for x in mat),noZ=best(x[5]for x in mat),
                  hist=A[history].bit_count(),zstar=first,histid=history,
                  delay=delays,seam=seam)
    rowlist=[[hex(v) for v in m[:6]]+m[6:] for m in mat]
    return profiles,[a,k,ws,u,rowlist]


def main():
    previous={(r[0],r[1]):r for r in map(json.loads,open("target/prev"))if r[2]<=4}
    records=list(map(json.loads,open("target/input")))
    assert len(previous)==len(records)==282
    costs=Counter()
    with open("target/profiles","w") as f, open("target/matrix","w") as m:
        for data,row in zip(records,map(json.loads,open("target/routes")),strict=True):
            p,table=evaluate(data,row,previous[tuple(row[:2])])
            print(json.dumps(p,separators=(",",":")),file=f)
            print(json.dumps(table,separators=(",",":")),file=m)
            c=row[-1]
            c.update(nodes=sum(c["nodes"]),paths=sum(len(z[3]) for z in row[3]),
                     roots=len(row[3]),live=p["live"])
            costs.update(c)
    print(dict(sorted(costs.items())))

if __name__=="__main__":
    main()
