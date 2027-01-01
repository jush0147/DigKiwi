"""#439 support enumeration, extended to require early masks and shortest witnesses."""
import sys, json, gzip, hashlib
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path
sys.path.insert(0,'../hidden_price')
from validate import words,holes,shape,TYPES,checkmove,advance
from proof import can_supply,landings
from sixth import controls
from verify import Game,sim

case=json.load(open(sys.argv[2]))
o=case['o']
G=o['garbage_rows']
assert o['remaining']>=9+G+2
H=holes(o)[:G]
q=o['current']+''.join(o['next'])
bag=words(o)
assert bag==case['bag']
cap=o['rows'][G:]
while cap and not cap[-1]:cap.pop()

if sys.argv[1]=='emit':
    for k,rows in shape.items():print(*k,len(rows),*rows)
    stock=sum(max(w.count(c)for w in bag)<<(2*i)for i,c in enumerate(TYPES))
    for R in range(10):
        for S in range(10):
            if R==H[-1] or R==S:continue
            print(10*R+S,1,500_000_000,1_000_000,G+3,G+2,TYPES.index(o['hold']),
                stock,len(cap),*cap,*H,R,S,*map(TYPES.index,q))
    sys.exit()
@cache
def check(cap,g,h,p,mov):
    _,r,x,y=mov
    masks=shape[p,r,x]
    cells=tuple((g+y+k,j)for k,row in enumerate(masks)for j in range(10)if row>>j&1)
    if cells[-1][0]>=20:return None
    # Equivalent terrain for movement. A connected piece never fits below
    # the first single-hole row because adjacent holes differ.
    rows=tuple([1023^(1<<((h+i)%10))for i in reversed(range(g))]+list(cap)+[0]*(20-g-len(cap)))
    dist=landings(rows,g,TYPES[p],False).get(cells)
    if dist is None:return None
    mask=list(rows)
    for u,v in cells:
        assert not mask[u]>>v&1
        mask[u]|=1<<v
    assert mask[:g].count(1023)==int(y<0)
    height=max(3,g-1)if y<0 else g if 1023 in mask else 9
    result=[row for row in mask[g:]if row!=1023]
    while result and not result[-1]:result.pop()
    if len(result)+height>20:return None
    return tuple(result),height,dist

from verify import Game,sim
@cache
def spawnable(cap,g,p):
    rows=[1022]*g+list(cap)+[0]*(20-g-len(cap))
    e=Game(dict(rows=rows,garbage_rows=g))
    e.start(p)
    assert e.active_y==sim.PIECE_DEFS[e.active_piece_id]['spawn'][1]
    return True

def keys(s):return tuple(4096*p+512*r+32*x+y+1 for p,r,x,y in s)

def enumerate_cases(raw):
    stats=Counter()
    witnesses={}
    menu=defaultdict(int)
    early=defaultdict(int)
    for line in raw:
        cols=line.split()
        if cols[0]=='B':
            R,S=divmod(int(cols[1]),10)
            prev=stats['paths']
            stats['pairs']+=1
            continue
        if cols[0]=='E':
            assert cols[-1]=='1'and int(cols[3])==stats['paths']-prev
            stats['visits']+=int(cols[2])
            continue
        assert cols[0]=='R'
        steps=tuple(tuple(int(a)for a in cols[j:j+4])for j in range(1,len(cols),4))
        stats['paths']+=1
        a=tuple(cap);g=G;d=0
        jR=jS=cut=0
        condition=[]
        for t,m in enumerate(steps,1):
            h=(H+[R,S])[d]
            nxt=check(a,g,h,m[0],m)
            if nxt is None:break
            condition.append((a,g,m[0],nxt[2]))
            a,g,dist=nxt
            d+=int(m[-1]<0)
            if g+d>G and not jR:jR=t
            if g+d>G+1 and not jS:jS=t
            if d==G+1 and not cut:cut=t
        else:
            assert 0<jR<=jS<cut and d==G+2
            some=False
            for w in bag:
                if not can_supply(o,steps,w):continue
                if any(dist+int(TYPES[p]!=c)>40 or not spawnable(a,g,c)
                       for (a,g,p,dist),c in zip(condition,q+w)):continue
                stem=keys(steps[:cut])
                menu[stem,w,R,jR,jS]|=1<<S
                if len(steps)==G+2:
                    early[stem,w,R,jR,jS]|=1<<S
                    witnesses[stem,w,R,S]=keys(steps)
                else:
                    witnesses.setdefault((stem,w,R,S),keys(steps))
                some=True
            stats['legal']+=some
    assert stats['pairs']==81
    expected={(tuple(z['stem']),z['w'],z['R'],z['jR'],z['jS']):z['mask']for z in case['items']}
    assert len(expected)==len(case['items'])and expected==menu
    expected_early={(tuple(z['stem']),z['w'],z['R'],z['jR'],z['jS']):z['early']for z in case['items']if z['early']}
    assert expected_early==early
    stats['early']=sum(x.bit_count()for x in early.values())
    stats['entries']=len(menu)
    return witnesses,stats

def verify(witnesses,stats):
    results=[]
    for (stem,w,R,S),path in sorted(witnesses.items()):
        h=H+[R,S]
        while len(h)<o['remaining']:h.append((h[-1]+1)%10)
        src=q+w
        while len(src)<len(path)+6:
            n=(o['locked']+1+len(src))%7
            src+=''.join(c for c in TYPES if not n or c not in src[-n:])
        a=o
        seq=[]
        for j,m in enumerate(path):
            g=a['garbage_rows']
            k=(['Hold']if TYPES[m>>12]!=a['current']else [])+controls(tuple(a['rows']),g,m)
            b=advance(a,k,src[j:],h[o['remaining']-a['remaining']:])
            checkmove(a,b,k,m)
            if j+1==len(stem):assert o['remaining']-b['remaining']==G+1
            if j+1<len(stem):assert o['remaining']-b['remaining']<=G
            seq.append(k)
            stats['locks']+=1
            a=b
        assert o['remaining']-a['remaining']==G+2
        results.append([w,R,S,list(path),seq])
    stats['scripts']=len(results)
    print(json.dumps(dict(stats=stats,scripts=results),separators=(',',':')))
if sys.argv[1]=='check':verify(*enumerate_cases(open(sys.argv[3])))
