"""Exploratory. Which possibilities disappear after tuning every linear deadline bonus?"""
import sys,gzip,json
from fractions import Fraction
from pathlib import Path
from collections import Counter
from audit import history,atoms,tables,scalar
from records import games,emit

def pareto(rows):
    high=-1
    out=[]
    for x,y in sorted(set(rows),reverse=True):
        if y>high:
            out.append((x,y))
            high=y
    return out

def supported(p,rows):
    # Intersect constraints for maximizing L + lambda E, all finite lambda >= 0.
    lo=Fraction(0)
    hi=None
    x,y=p
    for l,e in rows:
        if y==e:
            if x<l:return None
        elif y>e:lo=max(lo,Fraction(l-x,y-e))
        else:
            bound=Fraction(l-x,y-e)
            hi=bound if hi is None else min(hi,bound)
    return lo if hi is None or lo<=hi else None

def scores(W,tree):
    weight=lambda x:1 if x in (0,9)else 2
    wt=[weight(r)*weight(s)*272//(18-weight(r)) for w,r,s,e in W]
    def combine(branch):
        total=[(0,0)]
        for sub in branch.values():
            choices=best(sub)
            total=pareto((x+a,y+b)for x,y in total for a,b in choices)
        return total
    def best(t):
        if None in t:
            v=[0,0]
            mask=t[None]
            while mask:
                k=(mask&-mask).bit_length()-1
                v[W[k][-1]]+=wt[k]
                mask&=mask-1
            return [tuple(v)]
        return pareto(p for branch in t.values() for p in combine(branch))
    return {m:combine(branch)for m,branch in tree.items()}

def run(z,t):
    W=atoms(z['items'],True)
    make=history(z['items'],t['g'],W)
    code='0123456789'
    tree=make(code)
    x=scores(W,tree)
    for m,v in t['head']:
        assert [max(a for a,b in x[m]),max(b for a,b in x[m]),max(a+b for a,b in x[m])]==[v[6],v[0],v[8]]
    all_pts=pareto(p for ps in x.values()for p in ps)
    delayed=pareto(p for ps in scores(W,make('0000000000')).values()for p in ps)
    scalar_pts={p for p in all_pts if supported(p,all_pts) is not None}
    # lambda=0 may tie points dominated only in their early component.
    best={m for m,v in x.items() if max(a for a,b in v)==t['best'][6]}
    all_bonus=best|{m for m,v in x.items()if scalar_pts.intersection(v)}
    visible=not scalar_pts.issubset(delayed)
    # For nested policy sets, a missing supported vertex need not imply a
    # strict score loss if it lies inside a flat segment. Test envelope vertices.
    def vertex(p):
        if len(all_pts)==1:return True
        lo=supported(p,all_pts)
        if lo is None:return False
        higher=[Fraction(p[0]-x,y-p[1])for x,y in all_pts if y>p[1]]
        return not higher or lo<min(higher)
    detected=any(vertex(p)and p not in delayed for p in scalar_pts)
    assert detected<=visible
    assert (t['best'][5]<t['best'][6])<=detected
    if (z['i'],z['t'])==(50,35):
        # The factored certificate covers all demands with the unique loose winner.
        assert best=={8704}
        full,first,bonus=1,1,1
    else:
        build,count,gap=tables()
        full=build(tree)
        first=build({m:tree[m]for m in best})
        bonus=build({m:tree[m]for m in all_bonus})
    assert bonus!=full or first==full or best!=all_bonus
    witness=[]
    if bonus!=full:
        # Verify a shortest missing demand directly on the public history tree.
        def lost(mask):
            h=make(code,mask)
            return (scalar(h)==mask.bit_count() and
                    scalar({m:h[m]for m in all_bonus if m in h})<mask.bit_count())
        target=gap(full,bonus)
        sub=gap.witness(full,bonus)
        assert sub.bit_count()==target and lost(sub)
        witness=[w for k,w in enumerate(W)if sub>>k&1]
    return dict(i=z['i'],t=z['t'],moves=len(x),loose=len(best),sweep=len(all_bonus),
       looseLoss=int(first!=full),sweepLoss=int(bonus!=full),frontLoss=int(all_pts!=delayed),
       bonusLoss=int(detected),naturalLoss=int(t['best'][5]<t['best'][6]),
       winners=sorted(best),anyBonus=sorted(all_bonus),missing=witness)

if __name__=='__main__':
    dest=Path(sys.argv[1])
    rows=[]
    for i,end,obs,trials in games():
        for t in trials:
            z=json.loads(next(sys.stdin))
            assert (i,t['t'])==(z['i'],z['t'])
            if t['head']:rows.append(run(z,t))
    assert not sys.stdin.read().strip()
    emit(dest/'scalar.csv',rows)
    print(json.dumps(dict(viable=len(rows),summary={k:[sum(r[k]for r in rows),len({r['i']for r in rows if r[k]})]
        for k in ('moves','loose','sweep','looseLoss','sweepLoss','frontLoss','bonusLoss','naturalLoss')},
        missing=Counter(len(v['missing'])for v in rows if v['missing'])),indent=2))
