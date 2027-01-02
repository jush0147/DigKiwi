"""Independent Stacker enumeration from all zero-line openings, then actual replays."""
from cases import *
from collections import defaultdict

def square(b):
    return sum(r.bit_count() for r in b)

def options(h,c):
    yield c,h,''
    if c!=h:yield h,c,'H'

def native(tag,row,deep):
    a,h,boards,b,_=CASES[tag]
    db={}
    if not deep:
        for (v,g,x,p,q),results in read(tag+'-moves'):
            db[tuple(v),g,x,p,q]=[(d,tuple(w),k)for d,w,k in results]
    seen=set()
    def fill(keys):
        keys=set(keys)
        seen.update(keys)
        need=sorted(keys-db.keys())
        if need:
            assert deep
            for q,arr in zip(need,run('target/release/refill-reset',need),strict=True):
                db[q]=[(d,tuple(v),k) for d,v,k in arr]
    old=[(tuple(v),9-j,int(h[j]),a[j+1],False) for j,v in enumerate([[]]+boards[:-1])]
    init=tuple(boards[-1])
    fill(old+[(init,3,int(h[6]),p,True)for p in ('O',b[0])])
    opening=[]
    for i,(q,v) in enumerate(zip(old,boards,strict=True)):
        k,=[key for d,w,key in db[q]if d and list(w)==v]
        opening.append(('H' if i==0 else '')+k)
    roots=[]
    for p,hold,swap in options('O',b[0]):
        for d,v,k in db[init,3,int(h[6]),p,True]:
            if not d and square(v)==square(init)+4:
                roots.append((p,hold,v,swap+k))
    assert {(p,r,v)for p,r,v,k in roots}=={(p,r,tuple(v)) for p,r,v,rs in row[3]}
    assert len(roots)==len(row[3])
    ids={(p,r,tuple(v)):j for j,(p,r,v,rs)in enumerate(row[3])}
    hs={xy:tuple(map(int,h[6:]))+divmod(xy,10)for xy in worlds(tag)}
    layer=[(ids[p,r,v],r,v,9,0,xy,(),(k,))for p,r,v,k in roots for xy in hs]
    # Save one sixth action per successful five-lock row and world.
    wins={}
    for t in range(6):
        fill((v,g,hs[xy][d],p,d==t)for j,r,v,g,d,xy,path,keys in layer for p,n,s in options(r,b[t+1]))
        new=[]
        for j,r,v,g,d,xy,path,keys in layer:
            for p,n,s in options(r,b[t+1]):
                for dig,u,k in db[v,g,hs[xy][d],p,d==t]:
                    assert dig or t==d
                    nd=d+dig
                    nr=path+((p,*u),)
                    buttons=keys+(s+k,)
                    if nd==5:
                        assert t in (4,5)
                        wins.setdefault((j,xy,nr[:5]),opening+list(buttons))
                    else:
                        ng=g-1 if dig else 9 if square(u)==square(v)+4 else g
                        if t<5:new.append((j,n,u,ng,nd,xy,nr,buttons))
        layer=new
    assert seen==set(db)
    expected={(j,xy,tuple((p,*v)for p,v in seq))
              for j,(_,_,_,rs)in enumerate(row[3])for seq,at,ws in rs for xy,m in ws if m}
    assert set(wins)==expected,(len(wins),len(expected))
    save(tag+'-moves',([k,db[k]]for k in sorted(db)))
    print(tag,'native',len(roots),len(db),len(wins),'opening',opening,flush=True)
    return wins

def verify(tag,wins,deep):
    a,h,boards,b,_=CASES[tag]
    jobs=[]
    for z,xy,p in sorted(wins):
        hole=h+f'{xy:02d}'
        while len(hole)<100:hole+=str((int(hole[-1])+1)%10)
        assert all(x!=y for x,y in zip(hole,hole[1:]))
        jobs.append(dict(tag=f'{tag}-{z}-{xy}',pieces=a+b+'IJLOSTZ',garbage=hole,keys=wins[z,xy,p]))
    save(tag+'-input',jobs)
    if deep:save(tag+'-traces',run('target/release/verify',jobs))
    keymap={}
    locks=0
    for (z,xy,path),job,(label,tr,end) in zip(sorted(wins),jobs,read(tag+'-traces'),strict=True):
        assert label==job['tag'] and len(tr)==len(job['keys'])
        for j,v in enumerate(boards,1):assert tr[j][:3]==[j,9-j,v+[0]*(15-len(v))]
        assert tr[6][3:6]==['O',b[0],list(b[1:6])] and tr[6][7]==0
        assert tr[7][0:2]==[6,9] and tr[7][5][-1]==b[-1]
        prefix=[z]
        for t,(p,*v)in enumerate(path,7):
            assert tr[t][6]==p and (tr+[end])[t+1][2]==v+[0]*(15-len(v))
            # Same semantic public action must have a canonical key.
            prefix.append(path[t-7])
            top=job['garbage'][:tr[t][0]+1]
            assert keymap.setdefault((tuple(prefix),top),job['keys'][t])==job['keys'][t]
        assert end[0]==11 and len(tr)<=13
        locks+=len(tr)
    print(tag,'verified',len(jobs),'locks',locks,flush=True)

if __name__=='__main__':
    deep=sys.argv[1]=='deep'
    for tag,row in zip(CASES,read('fast'),strict=True):
        verify(tag,native(tag,row,deep),deep)
