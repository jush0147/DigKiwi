"""Independent Python hard-drop + refill replay of every executed edge."""
import csv, json, lzma, sys
from pathlib import Path
from run import ARMS
assert __debug__
PC='IJLOSTZ-'
spec=json.loads(Path('../../support/guideline.json').read_text())['minos']
# Compute each translated footprint, using coordinates, not the C++ move table.
tiles={}
for p in PC[:-1]:
    xy=spec[p]['coords']
    w=spec[p]['width']
    for r in range(4):
        row=min(i for i,j in xy)
        col=min(j for i,j in xy)
        for x in range(10+col-max(j for i,j in xy)):
            tiles[p,r,x]=sum(1<<((i-row)*10+j-col+x) for i,j in xy)
        xy=[(w-1-j,i) for i,j in xy]

def drop(obs,pieces,holes,cmd):
    d,g,hold,a,b=obs
    p=pieces[a]
    if cmd>=40:
        if hold=='-':
            p=pieces[a+1]
            a+=1
        else:
            p=hold
        hold=pieces[obs[3]]
    # Reattach all visible rows before dropping through the entire board.
    for c in holes[d:d+g]:
        b=(b<<10)|(1023^(1<<int(c)))
    m=tiles[p,cmd%40//10,cmd%10]<<170
    while m&1023==0 and not (b&(m>>10)):
        m>>=10
    assert not (m&b)
    b|=m
    cells=[b>>(10*y)&1023 for y in range((b.bit_length()+9)//10)]
    dig=cells[:g].count(1023)
    assert dig<=1
    lines=cells.count(1023)
    above=[m for m in cells[g:] if m!=1023]
    g=9 if not lines else max(3,g-dig)
    assert len(above)<=8
    return d+dig,g,hold,a+1,sum(m<<(10*y) for y,m in enumerate(above))

def h(arm,d,g):
    if d>=18:return g
    x=arm[d//9]
    gap=9-d%9
    k=9 if x=='F' else (2*(gap==1) if x=='L' else int(x))
    return min(g,gap+k)

def analyze(log,fh):
    out=csv.writer(fh,lineterminator='\n')
    out.writerow(['seed','arm','n','d','nodes','cutnodes','diff','first','last','risk',
                  *[f't{i}' for i in range(1,28)]])
    count=states=steps=0
    arms=[]
    for l in log:
        if l[0]=='S':
            if count:assert arms==ARMS
            _,seed,pieces,holes=l.split()
            assert len(holes)==100 and all(x!=y for x,y in zip(holes,holes[1:]))
            assert pieces[:2] not in ('SZ','ZS')
            assert all(sorted(pieces[i:i+7])==list(PC[:-1]) for i in range(0,len(pieces)-6,7))
            dec=[]
            edges={}
            paths={}
            arms=[]
            count+=1
        elif l[0]=='D':
            _,i,d,g,hold,a,b,n,p,t,*work=l.split()
            obs=(int(d),int(g),PC[int(hold)],int(a),int(b,16))
            opts=[int(p[j:j+2])-1 for j in range(0,len(p),2)]
            assert len(dec)==int(i) and len(opts)==len(t)==len(work)==int(g)
            # Before a non-hit goal, every longer goal has the same fallback.
            for j,x in enumerate(t):
                if x=='0':
                    assert len(set(t[j:]))==1 and len(set(opts[j:]))==1
                    break
                assert j+1<=int(x)<=5
            dec.append((obs,opts,t,int(n),list(map(int,work))))
            states+=1
        else:
            flag,arm,n,end,*ids=l.split()
            assert flag=='A' and len(ids)==int(n)
            arms.append(arm)
            obs=(0,9,'-',0,0)
            hits=[]
            nodes=short=risk=0
            path=[]
            for turn,key in enumerate(map(int,ids),1):
                state,opts,t,full,work=dec[key]
                assert state==obs,(seed,arm,turn,state,obs)
                d,g=obs[:2]
                j=h(arm,d,g)-1
                cmd=opts[j]
                assert cmd>=0
                nodes+=full
                short+=work[j]
                risk+=int(j+1<g and t[j]!='0')
                path.append((d,cmd))
                if (key,cmd) not in edges:
                    edges[key,cmd]=drop(obs,pieces,holes,cmd)
                obs=edges[key,cmd]
                if d<obs[0]:hits.append(turn)
            assert len(hits)==int(end)==obs[0] and len(hits)<=27
            paths[arm]=(path,hits,nodes,short,risk)
            steps+=int(n)
            if arm==ARMS[-1]:
                for policy,(q,v,c,s,r) in paths.items():
                    # First differing action vs FF, 00, LL (digs before decision).
                    ref=paths['FF'][0]
                    diff=next((d for (d,x),(_,y) in zip(q,ref) if x!=y),-1)
                    first=next((d for (d,x),(_,y) in zip(q,paths['00'][0]) if x!=y),-1)
                    late=next((d for (d,x),(_,y) in zip(q,paths['LL'][0]) if x!=y),-1)
                    out.writerow([seed,policy,len(q),len(v),c,s,diff,first,late,r,*v,*([121]*(27-len(v)))])
                # The analytic influence bound applies to their first disagreement.
                for k in range(5):
                    q=paths[str(k)*2][0]
                    for (d,x),(_,y) in zip(q,paths['FF'][0]):
                        if x!=y:
                            assert d<18 and 9-d%9+k<=5
                            break
    assert arms==ARMS
    print('Python verified games, unique decision states (within seed), locks:',count,states,steps)

if __name__=='__main__':
    op=lzma.open if sys.argv[1].endswith('.xz') else open
    with op(sys.argv[1],'rt') as log, open(sys.argv[2],'w',newline='') as fh: analyze(log,fh)
