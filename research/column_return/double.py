"""Project two digs with their ordered hole columns, then impose row constraints."""
from columns import forms,product,defaultdict,Counter,json
FULL=1023
def table(width=10):
    shapes=[(p,r)for p,r in forms(width)if r[0].bit_count()==1]
    by=defaultdict(list)
    for (p,a),(q,b)in product(shapes,repeat=2):
        if a[0]==b[0]:continue
        counts=tuple(sum(x>>i&1 for x in a+b)for i in range(width))
        inv=''.join(sorted((p[0],q[0])))
        by[inv,counts,a[0],b[0]].append((p,q))
    return by
def profiles(pair,F):
    # Only the original six bottom rows can be touched by two digging locks.
    def visit(i,rows,removed,history):
        if i==2:
            yield rows,removed,history
            return
        masks=F[pair[i]][1:]
        if any(m&rows[j][1] for j,m in enumerate(masks)):return
        work=rows.copy()
        for j,m in enumerate(masks):
            y,a=rows[j]
            work[j]=y,a|m
        for clear in range(1<<len(masks)):
            gone=[v for j,v in enumerate(work)if clear>>j&1]
            left=[v for j,v in enumerate(work)if not clear>>j&1]
            yield from visit(i+1,left,removed+gone,history+left)
    return visit(0,[(j,0)for j in range(6)],[],[])

def model(left,right):
    a,p,h=left
    b,q,g=right
    if len(a)!=len(b):return
    ones=[0]*6
    zeros=[0]*6
    for i,m in a+p+b+q:zeros[i]|=m
    for i,m in p+q:ones[i]|=FULL^m
    edges=[]
    for (i,m),(j,n)in zip(a,b):
        ones[i]|=n&~m
        ones[j]|=m&~n
        edges.append((i,j,FULL^(m|n)))
    while True:
        old=ones.copy()
        for i,j,mask in edges:
            ones[i]|=ones[j]&mask
            ones[j]|=ones[i]&mask
        if old==ones:break
    if any(y&n or y==FULL for y,n in zip(ones,zeros)):return
    if any((ones[i]|m)==FULL for i,m in h+g):return
    assert [ones[i]|m for i,m in a]==[ones[i]|m for i,m in b]
    return ones

def solve():
    F=dict(forms(10))
    pairs=table()
    frequency=Counter(map(len,pairs.values()))
    assert max(frequency)==2
    feasible=[]
    tests=0
    patterns=Counter()
    for (inv,v,x,y),alts in pairs.items():
        if len(alts)==1:continue
        patterns[inv]+=1
        for a,b in product(*(profiles(pair,F)for pair in alts)):
            tests+=1
            A=model(a,b)
            if A is not None:
                # In every surviving pair, the two routes clear opposite
                # original rows. These two masks are forced, not samples.
                missing=dict(a[1]+b[1])
                assert len(a[1])==len(b[1])==1 and set(missing)=={0,1}
                assert all((FULL^A[i])==missing[i] for i in (0,1))
                u=x.bit_length()-1
                v=y.bit_length()-1
                assert abs(u-v)==1 and inv=='JL'
                assert missing[0]==7<<(u-2 if v<u else u)
                assert missing[1]==15<<(u-2 if v<u else u-1)
                assert all(p[0][0]==('J'if v<u else 'L')for p in alts)
                feasible.append([inv,x,y,alts,A])
    assert len(feasible)==len({(x,y)for _,x,y,_,_ in feasible})==14
    print(json.dumps(dict(frequency=frequency,patterns=patterns,tests=tests,feasible=feasible)))
if __name__=='__main__':solve()
