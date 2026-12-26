"""Conditional tables. C is existence of an old-deadline rescue. Y reaches the second new hole."""
import json,sys,lzma
from collections import defaultdict
from functools import lru_cache
from itertools import zip_longest
sys.path.insert(0,'../second_hole')
from score import domain,P

@lru_cache(None)
def word_index(qs,m):
    last,exp,n=domain(qs,m)
    index={t:[(p,sum(1<<i for i in js)) for p,js in ext] for t,ext in exp.items()}
    return index,n,n*len(last)//len(qs)

def decode(a,z):
    """Per q, every action prefix with a C rescue, and (x,y,q) -> full-information Y hits."""
    assert a['id']==z['id']
    m=len(a['holes'])-2
    ix,n,N=word_index(a['q'],m)
    live={P.index(q):{} for q in a['q']}
    leaves=defaultdict(dict)
    for hs,rows in z['table']:
        h=tuple(hs)
        assert len(h)==m
        for (x,*t),v in rows:
            if x==10:
                assert t[1:]==[7]*3 and 0<v<4
                for q in live if t[0]==7 else [t[0]]:
                    s=live[q]
                    for i in range(m+1):
                        k=h[:i]
                        s[k]=min(s.get(k,2),int(v&1==0))
                continue
            assert x!=int(a['holes'][-1])
            # Build masks of possible last draws with Y, Y and C0, Y and C1.
            ys=(v|(v>>10)|(v>>20))&1023
            assert not ys&(1<<x)
            while ys:
                bit=ys&-ys
                ys-=bit
                y=bit.bit_length()-1
                for pre,slots in ix[tuple(t)]:
                    b=leaves[x,y,pre[0]].setdefault((h,pre),[0,0,0])
                    b[0]|=slots
                    if v&bit:b[1]|=slots
                    if (v|(v>>10))&bit:b[2]|=slots
    return m,n,N,live,leaves

def choose(row,other):
    # Maximise Y at each stop. At max Y/min C failure, retain extrema of joint successes.
    if row is None:return other
    vals=tuple(map(max,row[:-3],other[:-3]))
    if (row[0],-row[-3])==(other[0],-other[-3]):
        return vals+(row[-3],min(row[-2],other[-2]),max(row[-1],other[-1]))
    return vals+max([row,other],key=lambda t:(t[0],-t[-3]))[-3:]

def solve(leaf,live,budget,m,n,N,span,prior_done=False):
    def ok(h):return prior_done or live.get(h,2)<=budget
    def joint(v):return v[0] if prior_done else v[1+budget]
    clair=defaultdict(lambda:[0,0])
    states={}
    for (h,pre),v in leaf.items():
        union=clair[pre]
        union[0]|=v[0]
        union[1]|=joint(v)
        y=v[0].bit_count()
        j=joint(v).bit_count()
        assert not j or ok(h)
        loss=y-j if ok(h) else n
        states[h,pre]=tuple(y if not k or ok(h[:k]) else 0 for k in range(m+1))+(j,loss,j,j)
    # States are post-action, before next draw. For a dead prefix missing draws must also fail C.
    for k in range(m,1,-1):
        best={}
        for (h,t),row in states.items():
            key=h[:-1],t
            best[key]=choose(best.get(key),row)
        bands=defaultdict(list)
        for (h,t),row in best.items():bands[h,t[:-1]].append(row)
        states={}
        for (h,t),children in bands.items():
            parent=list(map(sum,zip(*children)))
            if not ok(h):
                parent[-3]=span[t]
            states[h,t]=tuple(parent)
    best=None
    by_b={}
    for (h,t),row in states.items():
        assert len(h)==len(t)==1
        by_b[h[0]]=row[0]
        if not ok(h):assert row[-3]==N
        best=choose(best,row)
    y0=best[0]
    j,l,a,b=best[-4:]
    cy,cj=(sum(z.bit_count() for z in d) for d in zip(*clair.values()))
    assert all(p>=q for p,q in zip(best[:m+1],best[1:m+2]))
    assert 0<=a<=b<=j<=y0<=cy<=N and j<=cj<=cy
    assert y0-j<=l<=N and l-y0+a>=0
    if ok(()):assert (y0>j)==(l>0)
    return best+(cy,cj),by_b

@lru_cache(None)
def spans(qs,m):
    out=defaultdict(int)
    last,_,n=domain(qs,m)
    for t in last:
        for i in range(1,m):out[t[:i]]+=n
    return out

def evaluate(i,a,z,ref):
    m,n,N,live,leaves=decode(a,z)
    span=spans(a['q'],m)
    done=a['dug']>=9
    new={}
    for (x,y,q),leaf in sorted(leaves.items()):
        pair=[]
        for b in (0,1):
            t,rows=solve(leaf,live[q],b,m,n,N,span,done)
            if b==0:
                first=rows
                for h,value in rows.items():new[h,P[q],x,y]=value
            else:assert first==rows and pair[0][0]==t[0] and pair[0][m+1]<=t[m+1]
            pair.append(t)
        yield [x,y,P[q],*pair]
    if ref:
        data={(h,q,x,y):v for q,r in ref['data'].items() for h,arr in r.items() for x,ys in arr for y,v in enumerate(ys) if v}
        assert new==data and N==ref['n'],i
    yield {P[q]:(-1 if done else s.get((),2)) for q,s in live.items()}

if __name__=='__main__':
    sources=[map(json.loads,open('target/'+p)) for p in ('roots','table')]
    sources.append(map(json.loads,lzma.open('../early_menu/corrected/rows.xz')))
    for i,(a,z,r) in enumerate(zip_longest(*sources)):
        result=list(evaluate(i,a,z,r))
        print(json.dumps([i,result[-1],result[:-1]],separators=(',',':')),flush=True)
    assert i==1841
