"""Cross-check the *full* old histories of two examples with native Stacker forward motion."""
from collections import defaultdict
from multiprocessing import Pool
from trees import *
sys.path.insert(0,'../contact_transfer')
from native import invoke,query
from study import static

def batch(keys):
    return [(k,[(bool(d),tuple(v)) for d,v in raw]) for k,raw in zip(keys,
           invoke('native',(query(*k,False) for k in keys)),strict=True)]

def native(t,limit):
    _,old,b,tape,_,_=t.case
    g=len(old)
    queue=[(tuple(b),g,tape[0],0,())]
    final=set()
    for n in range(g+limit):
        pending=defaultdict(list)
        for b,G,h,d,path in queue:
            x=int(old[d])
            c=tape[n+1]
            for p in sorted({h,c}):
                if n-d==limit and not static(list(b),x,p):continue
                pending[b,G,x,p].append((c if p!=c else h,d,path))
        add(pending)
        queue=[]
        for key,sources in pending.items():
            b,G,x,p=key
            for dug,v in locks[key]:
                zero=sum(z.bit_count() for z in v)==sum(z.bit_count() for z in b)+4
                H=9 if zero else max(3,G-dug)
                for h,d,path in sources:
                    if not dug and n-d==limit:continue
                    j=d+dug
                    a=path+((p,dug,v,H,h),)
                    if j==g:final.add(a)
                    else:queue.append((v,H,h,j,a))
        print('lock',n+1,'queue',len(queue),'keys',len(pending),'ends',len(final),flush=True)
    assert final==set(t.hist)
    return final

def add(keys):
    unseen=sorted(set(keys)-set(locks))
    for v in pool.imap(batch,(unseen[i:i+64] for i in range(0,len(unseen),64))):
        locks.update(v)

def tails(t):
    # Both first moves spend P by the second lock, so only direct digs of R and S remain.
    pins={}
    for j,hist in enumerate(t.hist):
        if hist[0]!=t.hist[2][0] and hist[0]!=t.hist[24][0]:continue
        assert len(hist)==6
        _,_,b,G,hold=hist[-1]
        assert hold=='S'
        add((b,G,x,p) for x in range(10) if x!=5 for p in (hold,'O'))
        rs=defaultdict(set)
        for x in range(10):
            if x==5:continue
            for p,left in [(hold,'O'),('O',hold)]:
                for d,v in locks[b,G,x,p]:
                    if not d:continue
                    rs[x].add((v,max(3,G-1),left))
        if not rs:continue
        pins[j]=dict(rs)
        for x,ends in sorted(rs.items()):
            print('R',j,x,sorted(ends))
            add((v,g,y,p) for v,g,h in ends for y in range(10) if y!=x for p in 'IJLOSTZ')
        for w,m in zip(t.words,t.pay[t.labels[j]],strict=True):
            mask=sum(1<<(10*x+y) for x,ends in rs.items() for y in range(10) if y!=x and
                      any(d for v,g,h in ends for p in (h,w[-1]) for d,z in locks[v,g,y,p]))
            assert m==mask
    assert sorted(pins)==[2,3,24,25]
    assert pins[2]==pins[24] and pins[3]==pins[25]
    assert all(set(a)=={3,4} for a in pins.values())

if __name__=='__main__':
    locks={}
    with Pool(3) as pool:
        for i,two in [(3517,False),(1566,True)]:
            _,case,c,r=next(row for row in rows(two) if row[0]==i)
            t=Tree(case,r)
            print(i,case)
            native(t,1+int(two))
            if not two:tails(t)
            print('exact set equality',len(t.hist),'histories','total queries',len(locks))
