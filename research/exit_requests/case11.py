"""Compare #313 at the cut after R. Compute the worst regret for fixed S messages."""
from trees import *
from itertools import product
sys.path.insert(0,'../third_handoff')
from commands import advance, follow, run

def endboard(j,r):
    return {2:{3:(687,6),4:(699,10)},3:{3:(463,6),4:(475,10)}}[2+j%2][r]

def tables(t):
    acts=json.load(open('case11.json'))
    early,late=acts['data']
    assert t.words==['OI','OJ','OL','OO','OS','OT','OZ']
    assert t.pay[2]==t.pay[24] and t.pay[3]==t.pay[25]
    assert list(t.exits.values())==list(range(30))
    def pin(j):
        a=t.hist[j]
        return ''.join(p for p,d,b,g,h in a), [min(2,sum(int(z[1]) for z in a[:n])+a[n-1][3]-5) for n in range(1,7)]
    for j in (2,3,24,25):print(j,pin(j))
    assert t.thresholds(2,3)==(2,2) and t.thresholds(24,25)==(2,1)
    for j,k in [(2,3),(24,25)]:
        assert t.hist[j][:4]==t.hist[k][:4] and t.hist[j][4]!=t.hist[k][4]
    for j in [2,24]:
        assert not any(any(t.pay[k]) for k,h in enumerate(t.hist)
            if h[0]==t.hist[j][0] and k not in [j,j+1])
    # Check all eight published path records with the corresponding reveal schedule,
    # physical exit and possible next-dig columns for every remaining draw.
    for item in acts['all']:
        r=item['r']
        actions,counts=zip(*item['path'])
        letters=''.join('IOTSZJL'[int(k[0])] for k in actions[:-1])
        j=next(k for k in (2,3,24,25) if pin(k)[0]==letters)
        assert tuple(pin(j)[1])==counts[:-1] and counts[-1]==2
        assert item['end']==[list(endboard(j,r)),3,'O']
        for w,mask in zip(t.words,t.pay[j]):
            assert item['next'].get(w[1],0)==((mask>>(10*r))&1023)
    blocks=[]
    win=set()
    edges=set()
    for w,a,b in zip(t.words,t.pay[2],t.pay[3],strict=True):
        for r in (3,4):
            l={s for s in range(10) if a>>(10*r+s)&1}
            z={s for s in range(10) if b>>(10*r+s)&1}
            win.update(w[1]+str(r)+str(s) for s in l|z)
            edges.update(product(l-z,z-l))
            blocks.append((w,r,l,z))
            print(w,r,sorted(l),sorted(z),'loss',min(len(l-z),len(z-l)))
    assert edges==set(product((6,8),(5,9)))
    assert win==set(early['counts']['natural'])==set(late['possible'])==set(early['possible'])
    p=set(late['counts']['natural'])
    assert p==set(early['counts']['delay'])
    for w,r,l,z in blocks:
        got={int(a[-1]) for a in p if a.startswith(w[1]+str(r))}
        assert got in (l,z) and len(got)==max(len(l),len(z))
    print('fixed first, preserve every R',len(blocks)*9,'known S',len(win),'late S',len(p),'of',81*len(t.words))
    return blocks

def menus(blocks):
    # A concrete static code for every alphabet budget. Verify both its worst case and dig value.
    for k in range(1,10):
        if k==1:groups=['0123456789']
        elif k==2:groups=['68','01234579']
        else:
            a,b='068','12579'
            groups=['34']
            for _ in range((k-3)//2):
                if len(b)>1:
                    groups+=list(b[:2])
                    b=b[2:]
                else:
                    groups+=list(a[:2])
                    a=a[2:]
            groups+=[a,b]
        assert len(groups)<=k and ''.join(sorted(''.join(groups)))=='0123456789'
        value=0
        for r in (3,4):
            cells=[set(map(int,s))-{r} for s in groups]
            for w,x,l,z in blocks:
                if x==r:value+=sum(max(len(C&l),len(C&z)) for C in cells)
            # Extremal 0/1 payoffs on all 2^9 assignments of the better endpoint.
            def regret(m):
                return sum(min(sum((m>>v)&1 for v in cell),
                               sum(1-((m>>v)&1) for v in cell)) for cell in cells)
            worst=max(regret(m) for m in range(1024) if not (m>>r)&1)
            assert worst==sum(len(cell)//2 for cell in cells)==(10-k)//2
        assert value==(20 if k==1 else 30)
        print('budget',k,groups,'dig',value,'worst loss',14*worst,'of 567')

def replay(t):
    _,old,b,tape,bag,left=t.case
    cases=[]
    # Intervene only on the two reported first actions. Verify every R-success path and both suffix sets.
    for j in (2,3,24,25):
        for wi,w in enumerate(t.words):
            for r in (3,4):
                for s in range(10):
                    if s==r:continue
                    seq=tape[1:]+w
                    holes=old+str(r)+str(s)
                    state=(tape[0],5,tuple(b),0,holes)
                    keys=[]
                    for p,d,v,G,h in t.hist[j]:
                        k,state=advance(seq,state,p,d,v)
                        keys.append(k)
                    k,state=advance(seq,state,'S',True,endboard(j,r))
                    keys.append(k)
                    last=follow(seq,state,'D')
                    assert bool(last)==bool((t.pay[j][wi]>>(10*r+s))&1)
                    if last:keys+=last
                    assert max(map(len,keys))<=40
                    cases.append(dict(tag=f'{j}.{w}.{r}{s}',keys=keys,pieces=seq+'IJLOSTZ'*2,
                                      garbage=holes+''.join(str((s+k)%10) for k in range(1,94)),
                                      start=[b+[0]*(9-len(b)),5,0,tape[0]]))
    traces=run(cases)
    for rec in cases:
        tr=traces[rec['tag']]
        j=int(rec['tag'].split('.')[0])
        assert tr[-1][0]==len(rec['keys'])-1
        assert tr[7][1:4]==[3,list(endboard(j,int(rec['tag'][-2])))+[0]*13,'O']
        assert tr[4][1]==(6 if j<20 else 3)
    with open('target/keys11','w') as out:
        for a in cases:print(json.dumps(a,separators=(',',':')),file=out)
    print('local replays',len(cases),'locks',sum(len(a['keys']) for a in cases))
if __name__=='__main__':
    _,case,_,rec=next(z for z in rows() if z[0]==3517)
    t=Tree(case,rec)
    menus(tables(t))
    replay(t)
