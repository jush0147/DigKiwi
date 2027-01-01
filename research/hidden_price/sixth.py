"""Start 48. Build a single contingent program per first placement.
Compute exact masses directly in the second engine using independent paths."""
from validate import weight,words,shape,advance,TYPES,holes,checkmove
from verify import Game,sim
from proof import points
import sys,json
from collections import deque, Counter
from functools import cache
from fractions import Fraction

@cache
def controls(rows,g,m):
    p,r,x,y=m>>12,(m>>9)&3,(m>>5)&15,(m&31)-1
    target={(g+y+j,i)for j,row in enumerate(shape[p,r,x])for i in range(10)if row>>i&1}
    e=Game(dict(rows=list(rows),garbage_rows=g))
    e.start(TYPES[p])
    q=deque([(e.active_x,e.active_y,0,[])])
    seen=set()
    while q:
        x,y,r,keys=q.popleft()
        if (x,y,r)in seen:continue
        seen.add((x,y,r))
        b=y
        while not e.check_intersection(x,b+1,r):b+=1
        if {(19-b-i,x+j)for i,j in points(TYPES[p],r)}==target:return keys+['HD']
        if len(keys)==39:continue
        if b>y:q.append((x,b,r,keys+['SD']))
        for d,k in [(-1,'Left'),(1,'Right')]:
            if not e.check_intersection(x+d,y,r):q.append((x+d,y,r,keys+[k]))
        for d,k in [(1,'CW'),(-1,'CCW'),(2,'Rot180')]:
            nr=(r+d)%4
            for u,v in sim.PIECE_DEFS[e.active_piece_id]['kicks'][r][d]:
                if not e.check_intersection(x+u,y-v,nr):
                    q.append((x+u,y-v,nr,keys+[k]))
                    break
    raise AssertionError(m)

def check(o,both,more,tail):
    one=json.load(open(both))
    two=json.load(open(more))
    data=json.load(open(o))
    root=data['observation']
    bag=words(root)
    assert len(bag)==6 and root['garbage_rows']==4 and holes(root)[3]==6
    five={(k,i):p for ([k],show,i,n),p in zip(one['entries'],one['paths'],strict=True)}
    six={(k,i):p for ([k],show,i,n),p in zip(two['entries'],two['paths'],strict=True)}
    assert all(len(five[k,i//10])==6 and len(p)==7 for (k,i),p in six.items())
    out=[]
    total=Counter()
    paths={}
    for k,seen,[(early,late)]in data['moves']:
        assert seen
        values=[0]*3
        byHole=Counter()
        counts=Counter()
        first=None
        for b,w in enumerate(bag):
            for R in range(10):
                if R==6:continue
                for S in range(10):
                    if S==R:continue
                    idx=b*100+R*10+S
                    prior=weight(R)*weight(S)*272//(18-weight(R))
                    counts['mass']+=prior
                    counts['scenarios']+=1
                    path=six.get((k,idx),five.get((k,idx//10)))
                    if not path:continue
                    h=holes(root)[:4]+[R,S]
                    while len(h)<root['remaining']:h.append((h[-1]+1)%10)
                    src=root['current']+''.join(root['next'])+w
                    src+=''.join(x for x in TYPES if x not in ('J',w))+TYPES
                    a=root
                    hits=[]
                    keys=[]
                    for j,m in enumerate(path):
                        g=a['garbage_rows']
                        pressed=(['Hold']if TYPES[m>>12]!=a['current']else [])+controls(tuple(a['rows']),g,m)
                        d=root['remaining']-a['remaining']
                        z=advance(a,pressed,src[j:],h[d:])
                        checkmove(a,z,pressed,m)
                        if j==0:
                            assert z['garbage_rows']==9 and z['remaining']==root['remaining']
                            assert z['next'][-1]==w and holes(z)[4:6]==[R,S]
                            if first is None:first=pressed
                            assert first==pressed
                        if z['remaining']!=a['remaining']:hits.append(j+1)
                        a=z
                        keys.append(pressed)
                        total['locks']+=1
                    assert len(hits)>=5 and hits[4]==len(five[k,idx//10])
                    assert (len(hits)>5)==((k,idx)in six)
                    for j,ok in enumerate([hits[4]<=6,True,len(hits)>5]):
                        if ok:values[j]+=prior
                    if len(hits)>5:byHole[R]+=prior
                    label=str(k)+'-'+str(idx if len(hits)>5 else idx//10)+'-'+str(len(hits))
                    saved=dict(path=path,keys=keys)
                    assert paths.setdefault(label,saved)==saved
                    counts['wonFive']+=1
                    counts['wonSix']+=len(hits)>5
        assert values[:2]==[early*272,late*272]
        assert counts['mass']==26112 and counts['scenarios']==486
        out.append(dict(k=k,x=(k>>5)&15,p=TYPES[k>>12],buttons=first,counts=counts,
                        scores=values,byHole=byHole,ratios=[str(Fraction(v,26112))for v in values]))
    scores=next(x['scores']for x in map(json.loads,open(tail))if x['i']==48)
    for order,val in scores.items():
        assert max((r['scores']for r in out),key=lambda a:tuple(a['ELN'.index(c)]for c in order))==val
    print(json.dumps(dict(unit=26112,outer=two['stats'],replay=total,roots=out,programs=paths),separators=(',',':')))
if __name__=='__main__':check(*sys.argv[1:])
