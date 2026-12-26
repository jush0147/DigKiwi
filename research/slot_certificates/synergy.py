"""Locate the two causes of complementarity among preparation times."""
from value import *
ALL="IJLOSTZ"
def subtest(v,n):
    return max((v[m|1<<i|1<<j]+v[m]-v[m|1<<i]-v[m|1<<j],m,i,j)
               for m in range(1<<n) for i in range(n) for j in range(i)
               if not m&(1<<i|1<<j))
def report(u,v,indices):
    n=len(u['holes'])+1
    d,values,byact=pay(u,dict(table=normalized(v)),range(1<<n))
    print(u['id'],'den',d,'menus',indices)
    print(' global',[values[k] for k in indices])
    for a,t in byact.items():
        if any(t[j]==values[j] for j in indices):
            print(' ',a,[t[j] for j in indices])
    return d,values,byact
u,v=next(looper('greedy.in','target/greedy'))
d,values,byact=report(u,v,[1,5,9,13])
print(' add one to {0}',[values[1|1<<j] for j in range(1,5)])
print(' values by bitmask',values)
assert values[1]==31==max(values[1|1<<j] for j in range(1,5))<values[13]==values[-1]==34
assert all(subtest(t,5)[0]<=0 for t in byact.values())
u,v=next(looper('complement.in','target/comp'))
indices=[9,13,41,45]
d,values,byact=report(u,v,indices)
act='llll!'
assert [byact[act][j] for j in indices]==[506,510,514,520]==[values[j] for j in indices]
tab=defaultdict(lambda:defaultdict(lambda:[set() for _ in indices]))
for a,b,j,f,k,q,x,r,path in v['hits']:
    if a!=act:continue
    for i,m in enumerate(indices):
        if j<0 or m&(1<<j):
            tab[x,q][b][i].update(set(ALL)-{q} if r=='-' else r)
def diff(z):return z[0]+z[3]-z[1]-z[2]
stats=[0]*4
oracle=[0]*4
for (x,q),rows in sorted(tab.items()):
    w=1 if x in (0,9) else 2
    best=[max(len(z[i]) for z in rows.values()) for i in range(4)]
    union=[len(set.union(*(z[i] for z in rows.values()))) for i in range(4)]
    assert diff(union)<=0
    for i in range(4):
        stats[i]+=w*best[i]
        oracle[i]+=w*union[i]
    if diff(best):
        print(' cell',x,q,'w',w,'legal',best,'oracle',union)
        for b,z in sorted(rows.items()):
            print('  ',b,[''.join(sorted(t)) or '-' for t in z])
print(' legal',stats,'cross',diff(stats),'oracle',oracle,'cross',diff(oracle))
assert stats==[506,510,514,520] and diff(oracle)<=0
for src,interval in [('dev',range(1058)),('trial',range(1058,1842))]:
    tested=viol=fixed=0
    for i,(a,z) in enumerate(looper('target/both','target/lazy')):
        if i not in interval or not z['table']:continue
        n=len(a['holes'])+1
        d,t,byact=pay(a,z,range(1<<n))
        tested+=1
        viol+=subtest(t,n)[0]>0
        fixed+=any(subtest(w,n)[0]>0 for w in byact.values())
    print(src,'positive',tested,'global violation',viol,'any fixed trigger violation',fixed)
