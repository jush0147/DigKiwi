"""Check the saturation and dominance claims and tabulate every query."""
from cases import P, cases, dump
from collections import Counter, defaultdict
import itertools
import json
import operator
from functools import reduce


def allbits(a):
    return reduce(operator.or_, a, 0)


def width(a):
    u = allbits(a)
    for n in range(len(a)+1):
        if any(allbits(z)==u for z in itertools.combinations(a,n)):
            return n
    raise AssertionError


def footprints():
    # Rotations directly from the data, with the single bottom cell at (0,0).
    data = json.load(open('../../support/guideline.json'))['minos']
    out = {}
    for p in P:
        z = data[p]
        v = z['coords']
        forms = set()
        for _ in range(4):
            low, col = min(v)
            foot = tuple(sorted((i-low,j-col) for i,j in v))
            if foot[1][0]:
                forms.add(foot)
            v = [(z['width']-j-1,i) for i,j in v]
        out[p] = sorted(forms)
    assert [len(out[p]) for p in P] == [1,2,2,0,1,3,1]
    return out


FORMS = footprints()


def static(b,x,p):
    out = {}
    for foot in FORMS[p]:
        rows = b+[0]*3
        direct = True
        for i,dx in foot[1:]:
            col = x+dx
            if col<0 or col>=10 or (rows[i-1]>>col)&1:
                break
            if any(r>>col&1 for r in b[i-1:]):
                direct = False
            rows[i-1] |= 1<<col
        else:
            v = tuple(r for r in rows if r!=1023)
            v = v[:max((j for j,r in enumerate(v,1) if r),default=0)]
            out[v] = (direct,foot)
    return out


def dominance(b,x,s,geom):
    # All first exits count. Only the SECOND move must be straight.
    if len(s)<3:
        return
    m = {geom[tuple(v)][1]: allbits((m & ~(1<<x))<<(10*j)
         for j,m in enumerate(line)) for v,_,_,_,_,line in s}
    h = next(m.pop(k) for k in list(m) if k[-1][0]==1)
    row, second = (b+[0,0])[:2]
    if row.bit_count()!=7:
        assert all(h & ~v == 0 for v in m.values())
    elif second.bit_count()==9:
        assert h==0
    else:
        assert all(v & ~h == 0 for v in m.values())


def score(c,tag,b,g,p,stats,locks,two,exceptions):
    c.update(stats)
    c['queries'] += 1
    assert [(v,m,f) for d,v,m,f in locks if d] == [(v,m,f) for v,m,f,*_ in two]
    for d,v,m,f in locks:
        assert m and not (f & ~m)
        kind = 'D' if d else 'P'
        c['edges_'+kind] += m.bit_count()
        c['lost_'+kind+'_'+p] += (m^f).bit_count()
    for x in range(10):
        bit = 1<<x
        s = [r for r in two if r[1]&bit]
        values = {tuple(e[0]) for e in s}
        early = {tuple(e[0]) for e in s if e[2]&bit}
        high = {tuple(e[0]) for e in s if e[3]&bit}
        geom = static(b,x,p)
        assert high == {v for v,(ok,_) in geom.items() if ok}
        assert high <= values <= geom.keys() and early <= values
        assert bool(early)==bool(values)
        if values:
            c['digest_'+p]+=1
            c['positive']+=1
            if p in 'JL' and len(geom)>1 and len(high)<len(geom):
                c['ambiguous_'+p]+=1
                if values != geom.keys():
                    c['over_'+p]+=1
            else:
                assert values == geom.keys()
        else:
            c['width_0']+=7
            c['straight_0']+=7
            continue
        dominance(b,x,s,geom)
        for j,q in enumerate(P):
            m = [e[4][j]&~bit for e in s]
            low = [e[5][j]&~bit for e in s]
            first = [v if e[2]&bit else 0 for v,e in zip(m,s)]
            k,ks = width(m),width(low)
            c['width_'+str(k)]+=1
            c['straight_'+str(ks)]+=1
            assert ks<=2
            loss = allbits(m) & ~allbits(first)
            c['worlds'] += allbits(m).bit_count()
            if loss:
                c['loss_tasks']+=1
                c['loss_worlds']+=loss.bit_count()
            if k==3:
                c['triple_'+q]+=1
            if loss or k==3:
                dump(exceptions,[tag,p,x,q,k,loss,m,first,low,[e[0] for e in s]])


def run():
    totals = defaultdict(Counter)
    with open('target/results') as a, open('target/two') as z, open('target/exceptions','w') as f:
        for tag,b,g in cases():
            for p in P:
                stats, locks = json.loads(next(a))
                score(totals[tag[0]],tag,b,g,p,stats,locks,json.loads(next(z)),f)
        assert not a.read() and not z.read()
    total = Counter()
    for c in totals.values():
        total.update(c)
    totals['total'] = total
    for k,c in totals.items():
        assert sum(c['width_'+str(i)] for i in range(4)) == c['queries']*70
        assert sum(c['straight_'+str(i)] for i in range(3)) == c['queries']*70
    with open('target/counts.json','w') as f:
        json.dump(dict(counts=totals, forms=FORMS),f,indent=2,sort_keys=True)
        f.write('\n')
    print(total)


if __name__ == '__main__':
    run()
