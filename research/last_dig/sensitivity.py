"""Minimum number of exits preserving all utilities with bounded spread."""
from collections import Counter,defaultdict
from fractions import Fraction

def sensitivity(long,first,X,B,rows,rootsets,both,required,bits,report,solve):
    spectrum=defaultdict(list)
    for m in long:
        # Compare m with every feasible competitor at m's most favorable corner.
        n=d=1
        for q in long:
            larger=(q&~m).bit_count()
            smaller=(m&~q).bit_count()
            if larger*d>smaller*n:n,d=larger,smaller
        spectrum[Fraction(n,d)].append(m)

    acc=()
    k=0
    curve=[]
    for rho,targets in sorted(spectrum.items()):
        acc=both([acc]+[required(first,X,m) for m in targets])
        k=solve(acc).bit_count()
        witness=list(bits(solve(acc)))
        assert set(m for p,events in spectrum.items() if p<=rho for m in events)<=set(rootsets(witness,X))
        curve.append(dict(above=str(rho),new=len(targets),size=k,menu=witness))
    assert acc==B
    uniform=max(long,key=int.bit_count)
    def project(keys):
        def counts(m):
            return Counter(tuple(dict(X=X[h//110],S=h//11%10,T=h%11)[k] for k in keys) for h in bits(m))
        base=counts(uniform)
        def diff(m):
            a=counts(m)
            gain=sum((a-base).values())
            loss=sum((base-a).values())
            if gain:
                return (Fraction(loss,gain),loss,gain,m)
        best=min((z for m in long if (z:=diff(m))),default=None)
        if not best:return None
        rho,loss,gain,m=best
        a=counts(m)
        return dict(rho=str(rho),loss=loss,gain=gain,high=[''.join(map(str,k)) for k in sorted(a-base)],
                    other_size=m.bit_count(),menu=report(required(first,X,m))['menu'])
    margins={k:project(k)for k in ['X','S','T','XS','XT','ST','XST']}
    # Integer weights at the first breakpoint. Recompute the best score
    # per opening before and just after to check for a forced change.
    high=set(margins['ST']['high'])
    def score(m,r):
        return sum(r if str(h//11%10)+str(h%11) in high else 36 for h in bits(m))
    firsts={}
    for routes in first:
        states=rootsets(routes,X)
        firsts[rows[routes[0]]['path'][0]]=[max(score(m,r)for m in states)for r in [36,41,42]]
    def winners(j):
        best=max(v[j]for v in firsts.values())
        return sorted(k for k,v in firsts.items()if v[j]==best)
    win=[winners(j)for j in range(3)]
    assert set(win[0]).isdisjoint(win[2])
    print('sensitivity',margins['ST'],win)
    return dict(curve=curve,margins=margins,first=firsts,winners=win)
