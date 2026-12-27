"""Matched two-order contrasts. Cross three binary order changes per root."""
from factor import *
def variants(r):
    i,t,(h,q,held,mask,*rest)=r
    for j in range(4):
        a=h if not j&1 else h[:2]+h[3]+h[2]
        b=q if not j&2 else q[:2]+q[3]+q[2]+q[4:]
        yield (i,t,(a,b,held,code(q[4:])|code(q[4:][::-1]),*rest))
def swappable(r):
    _,t,(h,q,held,mask,*rest)=r
    # The zero-based source for Current is t+1.
    return (t+3)%7!=6 and (t+5)%7!=6 and h[1]!=h[3]
def item(r,lines,up):
    i,t,(h,q,*rest)=r
    choices=[]
    for l in lines:
        m,u=parse(l,up)
        for seq in [q[4:],q[4:][::-1]]:
            choices.append({k for k,v in m.items() if v&code(seq)})
    out=dict(i=i,t=t)
    for name,k in [('hole34',2),('piece34',4),('piece56',1)]:
        c=Counter()
        for j,x in enumerate(choices):
            if j&k:continue
            y=choices[j^k]
            c['flip']+=bool(x)!=bool(y)
            c['both']+=bool(x and y)
            c['clash']+=bool(x and y and not x&y)
        for field in ['flip','both','clash']:out[name+'_'+field]=c[field]
    return out
def swap(b,s,d,n):
    roots=[r for r in inputs(s,n) if swappable(r)]
    jobs=[x for r in roots for x in variants(r)]
    d.mkdir(exist_ok=True,parents=True)
    blob=list(batch(b,jobs,['fast']))
    assert len(blob)==4*len(roots)
    dump(d/'swap.gz',('\n'.join(blob)+'\n').encode())
    print('matched',len(roots),len(jobs),sum('/' in l for l in blob),flush=True)
    for up in (False,True):
        out=[item(root,blob[4*i:4*(i+1)],up) for i,root in enumerate(roots)]
        table(d/('swap_hi.csv' if up else 'swap.csv'),out)
        for name in ['hole34','piece34','piece56']:
            flip,both,clash=[sum(z[name+'_'+k] for z in out) for k in ['flip','both','clash']]
            print(name,flip,both,clash,flip/(len(roots)*4),clash/both)
if __name__=='__main__':swap(*map(Path,sys.argv[1:4]),int(sys.argv[4]))
