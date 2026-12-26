"""Evaluate the legal two-reveal tree. Each policy uses identical roots."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from itertools import zip_longest
from functools import lru_cache
import csv,sys,json
pieces='IJLOSTZ'
policies='all one none split paired no_block no_cover no_double no_mid no_clear no_zero'.split()
extra='oracle early_r early_s both fix_c blind_b blind_bc'.split()
def weight(x):
    return 1 if x in (0,9) else 2
def pos(flag):
    return (flag&7)-1
@lru_cache(None)
def classes(g,R,j,k):
    u,v=pos(j),pos(k)
    assert (j==0 or 0<=u<=g) and (k==0 or j and u<=v<=g)
    assert not k&32
    assert not j&32 or (k and v==u and k&16 and not k&8)
    mid1=bool(j&8 and 0<u<g and R>=9+u)
    # A zero on the same slot is not a second rise if the previous P already filled it.
    mid2=bool(k&8 and 0<v<g and R>=9+v and (u!=v or not j&8))
    flags=(True,not k,not j,not k or u!=v,not k or u==v,not j&32,not j&32 or bool(j&16),
           not(mid1 and mid2),not(mid1 or mid2),
           (not j or j&8) and (not k or k&8),not (j&8 or k&8))
    return tuple(i for i,b in enumerate(flags) if b)

def domain(a):
    g=len(a['holes'])
    def remain(qs,q):return tuple(p for p in qs if p!=q) if len(qs)>1 else tuple(range(7))
    qs=tuple(pieces.index(q) for q in a['q'])
    rs={q:remain(qs,q) if g>=4 else (7,) for q in qs}
    ss={(q,r):remain(rs[q],r) if g>=5 else (7,) for q in qs for r in rs[q]}
    den=(18-weight(int(a['holes'][-1])))*sum(map(len,ss.values()))
    assert len(set(map(len,ss.values())))==1 and len(set(map(len,rs.values())))==1
    return qs,rs,ss,den

def expand(a,rows):
    qs,rs,ss,_=domain(a)
    masks={k:sum(1<<v for v in l) for k,l in ss.items()}
    g=len(a['holes'])
    R=min(20,a['remaining'])
    for j,k,x,q,r,s in rows:
        assert x!=int(a['holes'][-1])
        assert (q==7)==(g+bool(j)+bool(k)<5)
        assert (r==7)==(g+bool(j)+bool(k)<6)
        assert (s==7)==(g+bool(j)+bool(k)<7)
        for y in qs if q==7 else (q,):
            for z in rs[y] if r==7 else (r,):
                mask=masks[y,z] if s==7 else 1<<s
                assert mask&masks[y,z]==mask
                yield x,y,z,mask,classes(g,R,j,k)

def get(a,z,cells=False):
    assert a['id']==z['id']
    qs,rs,ss,den=domain(a)
    n=len(policies)
    whole=defaultdict(int)
    early_r=Counter()
    early_s=Counter()
    both=Counter()
    fix_c=Counter()
    blind_b=blind_bc=0
    # (x,q) -> per-policy optimum after the first reveal
    first=defaultdict(lambda:[0]*n)
    for b,children in z['table']:
        second=defaultdict(lambda:[0]*n)
        un=defaultdict(int)
        for c,tags in children:
            ct=defaultdict(lambda:[0]*n)
            for x,q,r,mask,conditions in expand(a,tags):
                row=ct[x,q,r]
                for i in conditions:row[i]|=mask
            frozen=Counter()
            for key,m in ct.items():
                x,q,r=key
                un[key]|=m[0]
                frozen[x,q]+=m[0].bit_count()
                best=second[key]
                for i,v in enumerate(m):
                    if v and (u:=v.bit_count())>best[i]:best[i]=u
            for key,w in frozen.items():fix_c[key]=max(fix_c[key],w)
            blind_bc=max(blind_bc,sum(weight(x)*v for (x,q),v in frozen.items()))
        noncausal=Counter()
        for key,m in un.items():
            x,q,r=key
            whole[key]|=m
            both[key]=max(both[key],m.bit_count())
            noncausal[x,q]+=m.bit_count()
        for key,w in noncausal.items():early_s[key]=max(early_s[key],w)
        t=defaultdict(lambda:[0]*n)
        for key,opt in second.items():
            x,q,r=key
            early_r[key]=max(early_r[key],opt[0])
            out=t[x,q]
            for i,v in enumerate(opt):out[i]+=v
        for key,row in t.items():
            opt=first[key]
            for i,v in enumerate(row):opt[i]=max(opt[i],v)
        blind_b=max(blind_b,sum(weight(x)*row[0] for (x,q),row in t.items()))
    scores=[sum(weight(x)*v[i] for (x,q),v in first.items()) for i in range(n)]
    vals=dict(zip(policies,scores))
    vals.update(oracle=sum(weight(x)*v.bit_count() for (x,q,r),v in whole.items()),
                early_r=sum(weight(x)*v for (x,q,r),v in early_r.items()),
                early_s=sum(weight(x)*v for (x,q),v in early_s.items()),
                both=sum(weight(x)*v for (x,q,r),v in both.items()),fix_c=sum(weight(x)*v for (x,q),v in fix_c.items()),blind_b=blind_b,blind_bc=blind_bc)
    s=vals
    assert 0<=s['none']<=s['one']<=min(s['split'],s['paired'],s['no_block'])
    assert s['no_block']>=s['split'] and s['no_cover']>=s['no_block']
    assert s['no_double']>=max(s['paired'],s['no_mid'],s['one'])
    assert max(scores)<=s['all']<=min(s['early_r'],s['early_s'])<=max(s['early_r'],s['early_s'])<=s['both']<=s['oracle']<=den
    assert s['blind_bc']<=min(s['fix_c'],s['blind_b'])<=max(s['fix_c'],s['blind_b'])<=s['all']
    if len(a['holes'])==3:assert s['oracle']==s['all']==s['fix_c']
    if len(a['holes'])<=4:assert s['early_s']==s['all']
    if cells:return first
    return dict(id=z['id'],g=len(a['holes']),den=den,**vals)

def process(file):
    def readcsv(name):return list(csv.DictReader(open(name)))
    old=readcsv('../prep_timing/dev.csv')+readcsv('../prep_timing/trial.csv')
    agg=Counter()
    result=[]
    for i,(a,z,r) in enumerate(zip_longest(map(json.loads,open('target/roots')),map(json.loads,open(file)),old)):
        v=get(a,z)
        assert v['id']==r['id']
        assert F(v['one'],v['den'])==F(int(r['actual']),int(r['den'])),(i,v,r)
        agg.update(z['stats'])
        result.append(dict(source='dev' if i<1058 else 'trial',**v))
    print(len(result),agg)
    return result
if __name__=='__main__':
    data=process(sys.argv[1])
    with open(sys.argv[2],'w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
