"""Regenerate the example by full Stacker move enumeration, then replay all successes."""
import sys,json,subprocess
sys.path[:0]=['../refill_reset']
from cases import read, save, run
from engine import options, square

BAGS=('OJSLZIT','OITSLJZ','OIJLSTZ')
HOLES='689050827'
BOARDS=[(),(12,12),(124,12),(508,140),(1020,908),(910,),(1022,),(1,1),(121,1),(1017,1),(3,)]
H=(('T',1017,1),('S',3))
ROOT=['I','O',[121,1]]
REQ=[0,0,94,[1,1],'OITSLJZ',[8,2,7],'O']
WORLDS=[10*x+y for x in range(10)for y in range(10) if x!=7 and y!=x]

def fast(deep):
    for name,args in [('paths',()),('serial',('slow',))]:
        if deep:
            save(name,run('../sixth_preview/target/release/sixth-preview',[REQ],args))
    a,=read('paths')
    b,=read('serial')
    assert a[:4]==b[:4] and a[3][10][:3]==ROOT and not a[4]['upper'] and not b[4]['upper']
    print('z',len(a[3]),'full root rows',len(a[3][10][3]),'all rows',sum(len(r[3])for r in a[3]))
    return a

def enumerate_all(row,deep):
    db={}
    if not deep:
        for (v,g,x,p,q),results in read('moves'):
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
    # First lock O, then six digs, first refill I, dig T and S.
    keys=[]
    g=9
    d=0
    for i,p in enumerate('OJSLZTIITS'):
        dig=i not in (0,7)
        q=BOARDS[i],g,int(HOLES[d]),p,not dig
        fill([q])
        k,=[k for dug,w,k in db[q]if dug==dig and w==BOARDS[i+1]]
        keys.append(('H' if i in (5,6)else '')+k)
        d+=dig
        g=g-1 if dig else 9
    assert (d,g)==(8,7)
    print('opening',keys)
    hs={xy:(7,*divmod(xy,10))for xy in WORLDS}
    layer=[('O',BOARDS[-1],7,0,xy,(),())for xy in hs]
    wins={}
    for t,c in enumerate('LJZO'):
        fill((v,g,hs[xy][d],p,d==t)for r,v,g,d,xy,path,buttons in layer for p,n,s in options(r,c))
        new=[]
        for r,v,g,d,xy,path,buttons in layer:
            for p,n,s in options(r,c):
                for dig,u,k in db[v,g,hs[xy][d],p,d==t]:
                    assert dig or t==d
                    nd=d+dig
                    nr=path+((p,*u),)
                    moves=buttons+(s+k,)
                    if nd==3:
                        assert t in (2,3)
                        wins.setdefault((xy,nr[:3]),keys+list(moves))
                    elif t<3:
                        ng=g-1 if dig else 9 if square(u)==square(v)+4 else g
                        new.append((n,u,ng,nd,xy,nr,moves))
        layer=new
    assert seen==set(db)
    save('moves',([k,db[k]]for k in sorted(db)))
    expected={(xy,tuple((p,*v) for p,v in seq[2:])) for seq,at,ws in row[3][10][3]
              if tuple((p,*v) for p,v in seq[:2])==H for xy,m in ws if m}
    assert set(wins)==expected,(len(wins),len(expected))
    print('native',len(db),'queries',len(wins),'winning rows',len({xy for xy,p in wins}),'worlds')
    return wins

def verify(wins,deep):
    assert all(sorted(b)==list('IJLOSTZ') for b in BAGS)
    req=[]
    for xy,p in sorted(wins):
        h=HOLES+f'{xy:02d}'
        while len(h)<100:h+=str((int(h[-1])+1)%10)
        assert all(i!=j for i,j in zip(h,h[1:]))
        req.append(dict(tag=str(xy),pieces=''.join(BAGS),garbage=h,keys=wins[xy,p]))
    save('input',req)
    if deep:save('traces',run('target/release/verify',req))
    canonical={}
    locks=0
    for (xy,path),job,(label,tr,end)in zip(sorted(wins),req,read('traces'),strict=True):
        assert str(xy)==label and len(tr)==len(job['keys']) and end[0]==11
        assert tr[7][3:6]==['O','I',list('TSLJZ')] and tr[8][5][-1]=='O'
        assert tr[10][3:6]==['O','L',list('JZOIJ')]
        for i,b in enumerate(BOARDS):
            d=i-(i>0)-(i>7)
            assert tr[i][:3]==[d,(9-d if i<=7 else 9-(d-6)),list(b)+[0]*(15-len(b))]
        for j,(p,*v)in enumerate(path,10):
            assert tr[j][6]==p and (tr+[end])[j+1][2]==v+[0]*(15-len(v))
            public=(path[:j-9],job['garbage'][:tr[j][0]+1])
            assert canonical.setdefault(public,job['keys'][j])==job['keys'][j]
        locks+=len(tr)
    print('verified',len(req),'locks',locks)

if __name__=='__main__':
    deep=sys.argv[1]=='deep'
    verify(enumerate_all(fast(deep),deep),deep)
