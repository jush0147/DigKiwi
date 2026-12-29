"""Exact exit menus after conditioning on R=2 in #319. Run bridge.mjs first."""
from collections import defaultdict,Counter
from sensitivity import sensitivity
import json,sys,itertools
from functools import cache
from pathlib import Path
d=Path(sys.argv[1])
case=json.loads((d/'bridge.json').read_bytes())
rows=case['rows']
X=case['o']['last']
R=case['r']
S=[s for s in range(10) if s!=R]
def group(ids,f):
    out=defaultdict(list)
    for i in ids:out[f(rows[i])].append(i)
    return out
def early(z):return tuple(z['path'][:z['atS']])
def late(z):return tuple(z['path'][:z['atT']])
def support(i,x,s):
    if x=='?':return int(str(s)in rows[i]['hits'])
    if str(s) not in rows[i]['hits']:return 0
    # Lowercase asks to keep S and T utilities in the same tree.
    return rows[i]['hits'][str(s)][x.upper()] | (1024 if x.islower() else 0)
def union(v):
    y=0
    for x in v:y|=x
    return y
def maxima(v):
    a=sorted(set(v),key=lambda m:-m.bit_count())
    b=[]
    for m in a:
        if all(m&~t for t in b):b.append(m)
    return b
def mult(units):
    return [union(terms)for terms in itertools.product(*units)]
def acts(ids,x):
    answers=[]
    for pre,group1 in group(ids,early).items():
        groups=group(group1,late)
        terms=[maxima(union(support(i,x,s)for i in a) << (s*11) for a in groups.values()) for s in S]
        answers.extend(mult(terms))
    return maxima(answers)
def rootsets(ids,words):
    aa=[]
    for first,ls in group(ids,lambda z:z['path'][0]).items():
        blocks=[acts(ls,x)for x in words]

        aa+=mult([[q<<(j*110)for q in qs]for j,qs in enumerate(blocks)])

    return maxima(aa)

# A clause is a bit set of routes. A feasible menu meets each clause.
# Empty list is true. The sole empty clause is false.
def small(clauses):
    out=[]
    for a in sorted(set(clauses),key=lambda k:(k.bit_count(),k)):
        if not any((a&b)==b for b in out):out.append(a)
    return tuple(out)
def either(operands):
    res=(0,)
    for a in operands:
        if a==(0,):continue
        res=small(x|y for x in res for y in a)
    return res
def both(parts):
    acc=[]
    for p in parts:
        if p==(0,):return (0,)
        acc.extend(p)
    return small(acc)
def bits(m):
    while m:
        b=m&-m
        yield b.bit_length()-1
        m^=b
def required(first,words,target):
    return either(both(after(a,x,(target>>(110*j))&((1<<110)-1))
                       for j,x in enumerate(words))for a in first)
@cache
def after(a,x,mask):
    return either(prefix(tuple(b),x,mask)for b in group(a,early).values())
@cache
def prefix(b,x,mask):
    return both(choice(b,x,s,(mask>>(11*s))&2047)for s in S)
@cache
def choice(b,x,s,bits_needed):
    return either(small(sum(1<<i for i in c if support(i,x,s)>>h&1) for h in bits(bits_needed))
                  for c in group(b,late).values())
@cache
def solve(clauses):
    if not clauses:return 0
    assert clauses[0]
    return min((1<<i|solve(tuple(m for m in clauses if not m>>i&1))
                for i in bits(clauses[0])),key=int.bit_count)

def report(c):
    return dict(clauses=[list(bits(k)) for k in c],menu=list(bits(solve(c))))

def survey(ids,words):
    targets=rootsets(ids,words)
    first=[tuple(a) for a in group(ids,lambda z:z['path'][0]).values()]
    c=both(required(first,words,m)for m in targets)
    z=report(c)
    assert set(rootsets(z['menu'],words))==set(targets)
    z['maximal']=len(targets)
    z['best']=max(map(int.bit_count,targets))
    z['best_sets']=sum(m.bit_count()==z['best'] for m in targets)
    return z,c,targets

ids=[i for i,z in enumerate(rows)if z['hits']]
a,A,short=survey(ids,'?')
b,B,long=survey(ids,X)
c,C,joint=survey(ids,X.lower())
a['sets']=sorted(''.join(str(j//11) for j in bits(m))for m in short)
assert b['best_sets']==1
first=[tuple(g)for g in group(ids,lambda z:z['path'][0]).values()]
U=required(first,X,max(long,key=int.bit_count))
out=dict(S=a,T=b,joint=c,uniformT=report(U),S_and_uniformT=report(both([A,U])),
         both_separately=report(both([A,B])))

def minima(clauses,k):
    if not clauses:
        yield ()
    elif k:
        for i in bits(clauses[0]):
            for rest in minima(tuple(m for m in clauses if not m>>i&1),k-1):
                yield tuple(sorted((i,*rest)))
plain=set(minima(A,len(a['menu'])))
perf=Counter(max(map(int.bit_count,rootsets(h,X)))for h in plain)

assert B==C==both([A,B])
assert a['sets']==['013456','013469','013569','0145679','13459','34569']
assert sum(m.bit_count() for m in B)==union(B).bit_count()==25
out['short_menus']=[dict(menu=h,T=max(map(int.bit_count,rootsets(h,X))))for h in sorted(plain)]
out['T_by_short']=dict(sorted(perf.items()))

# Alternative lower bound. Find a demand for each disjoint clause.
# A scalar dynamic program on individual moves must lose at least
# one demanded bit when all exits in the clause are removed.
def value(ids,demand):
    @cache
    def dp(routes,t,x,s,h):
        if not routes:return 0
        z=rows[routes[0]]
        if x<0 and t:
            return sum(dp(routes,t,j,s,h)for j in range(len(X)))
        if s<0 and z['atS']<=t:
            return sum(dp(routes,t,x,k,h)for k in S)
        if h<0 and z['atT']<=t:
            return sum(dp(routes,t,x,s,k)for k in range(10) if k!=s)
        if t==len(z['path']):
            assert len(routes)==1 and min(x,s,h)>=0
            return int((demand>>(110*x+11*s+h)) & (support(routes[0],X[x],s)>>h) & 1)
        return max(dp(tuple(g),t+1,x,s,h) for g in group(routes,lambda v:v['path'][t]).values())
    return dp(tuple(ids),0,-1,-1,-1)

proof=[]
needed=set(B)
for target in long:
    for clause in required(first,X,target):
        if clause not in needed:continue
        needed.remove(clause)
        without=value([i for i in ids if not clause>>i&1],target)
        assert without<target.bit_count()==value(b['menu'],target)
        proof.append(dict(drop=list(bits(clause)),max_without=without,
                          events=[X[h//110]+str(h//11%10)+str(h%11)for h in bits(target)]))
    if not needed:break
assert not needed
out['packing']=proof
all_bits=(1<<(110*len(X)))-1
assert value(range(len(rows)),all_bits)==value([165],all_bits)==154
assert value([i for i in ids if i!=165],all_bits)<154
for item in out['short_menus']:assert value(item['menu'],all_bits)==item['T']
print(a['maximal'],b['maximal'],c['maximal'],len(proof),perf)
(d/'menu.json').write_text(json.dumps(out,indent=1)+'\n')

u=sensitivity(long,first,X,B,rows,rootsets,both,required,bits,report,solve)
(d/'sensitivity.json').write_text(json.dumps(u,indent=1)+'\n')

# After publication, also score the rounded Jstris distribution on R=2.
def tickets(h):
    return 1 if h in (0,9) else 2

def price(mask):
    return sum(272*tickets(h//11%10)*tickets(h%11)//(18-tickets(h//11%10))
               for h in bits(mask))

universe=sum(1<<(j*110+11*s+t) for j in range(len(X)) for s in S
             for t in range(10) if t!=s)
assert universe.bit_count()==324 and price(universe)==17408
scores={rows[f[0]]['path'][0]:max(map(price,rootsets(f,X)))for f in first}
top=max(map(price,long))
unique,=[m for m in long if price(m)==top]
winner=report(required(first,X,unique))
assert winner['menu']==[207] and top==8248
rounded=dict(mass=price(universe),first=scores,uniform_winner=price(max(long,key=int.bit_count)),
             weighted_winner=top,worlds=unique.bit_count(),required=winner)
(d/'kernel.json').write_text(json.dumps(rounded,indent=1)+'\n')
