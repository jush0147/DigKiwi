"""Independent analysis of a selected blind-panel trade-off, after inspection."""
from validate import words,holes,shape,weight,TYPES
from game_data import games
from proof import can_supply,landings
import sys,json
from collections import Counter
from functools import cache

case=int(sys.argv[1])
t0={14:141,19:56,48:120}[case]
extra=len(sys.argv)>1 and sys.argv[2].endswith("2")
if extra:assert case==48
o=next(games(ids=[case]))[1][t0]['observation']
G=o['garbage_rows']
assert G in (3,4,5) and o['remaining']>=9+G+1
U=G-3
cap=o['rows'][G:]
while cap and not cap[-1]:cap.pop()
q=o['current']+''.join(o['next'])
H=holes(o)[:G]
bag=words(o)
pool=''.join(c for c in TYPES if any(c in w for w in bag))
assert all(len(set(w))==len(w)==U for w in bag)
if sys.argv[2].startswith('emit'):
    for k,rows in shape.items():print(*k,len(rows),*rows)
    for j in range(100 if extra else 10):
        hidden=list(divmod(j,10)) if extra else [j]
        if H[-1]==hidden[0] or (extra and hidden[0]==hidden[1]):continue
        a=cap
        print(j,1,500_000_000,1_000_000,G+3,G+1+int(extra),TYPES.index(o['hold']),
            sum(1<<(2*TYPES.index(c))for c in pool),len(a),*a,*H,*hidden,*map(TYPES.index,q))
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

def filter_paths(raw):
    stats=Counter()
    observed={}
    samples={}
    for line in raw:
        cols=line.split()
        if cols[0]=='B':
            R=int(cols[1])
            hidden=list(divmod(R,10)) if extra else [R]
            prev=stats['paths']
            continue
        if cols[0]=='E':
            assert cols[-1]=='1'and int(cols[3])==stats['paths']-prev
            stats['outerVisits']+=int(cols[2])
            continue
        assert cols[0]=='R'
        steps=tuple(tuple(int(a)for a in cols[j:j+4])for j in range(1,len(cols),4))
        stats['paths']+=1
        a=tuple(cap);g=G;d=0;reveal=0
        condition=[]
        for t,m in enumerate(steps):
            h=(H+hidden)[d]
            nxt=check(a,g,h,m[0],m)
            if nxt is None:break
            condition.append((a,g,m[0],nxt[2]))
            a,g,dist=nxt
            d+=int(m[-1]<0)
            if g+d>G and not reveal:reveal=t+1
        else:
            assert reveal and d==G+1+int(extra)
            if case==48:assert reveal==1 and steps[0][-1]>=0 and condition[1][1]==9
            prefix=keys(steps[:max(U,reveal)])
            some=False
            for i,w in enumerate(bag):
                if not can_supply(o,steps,w):continue
                if any(dist+int(TYPES[p]!=c)>40 or not spawnable(a,g,c)
                       for (a,g,p,dist),c in zip(condition,q+w)):continue
                tag=(prefix,reveal,(100 if extra else 10)*i+R)
                if len(steps)<observed.get(tag,9):
                    observed[tag]=len(steps)
                    if case==48:samples[tag]=keys(steps)
                some=True
            stats['legal']+=some
    assert set((v[2]//(10 if extra else 1))%10 for v in observed)<=set(range(10))-{H[-1]}
    print(json.dumps(dict(stats=stats,paths=[samples[k]for k in sorted(samples)],entries=[[list(s),r,w,n]for (s,r,w),n in sorted(observed.items())]),separators=(',',':')))

if sys.argv[2].startswith('filter'):filter_paths(open(sys.argv[3]))
