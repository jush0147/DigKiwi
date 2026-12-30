"""Fixed root, legal deadlines, permission delays and the historical census."""
from itertools import combinations
from math import factorial
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
import json,sys
from proof import parse,value,can_supply,TYPES

def exposure(case,raw):
    p=case['problem']
    bag=p['bag']
    routes={s:[j for j,w in enumerate(bag)if can_supply(case['o'],s,w)]for s in raw}
    return dict(count=len(raw),firstActions=[dict(step=s,n=sum(r[0]==s for r in raw),
                legalInformation=value({r:z for r,z in routes.items() if r[0]==s},bag))
                for s in sorted({r[0]for r in raw})],legalInformation=value(routes,bag),
                oracle=len(set().union(*routes.values())))

def certificate(case):
    p=case['problem']
    m=len(p['pool'])
    output=[]
    union=set()
    for key,scripts in case['scripts'].items():
        arm={i:x for i,x in enumerate(p['list'])if '/'.join(map(str,x['steps'][0]))==key}
        byCoverage={}
        for i,x in arm.items():
            supply=''.join(TYPES[a[0]]for a in x['steps'][6:])
            n=len(supply)
            full=factorial(m-n)
            if x['kept']in supply:
                j=supply.index(x['kept'])+1
                full=factorial(m-n+1)*2**(n-j)
            assert full==len(x['indices'])*factorial(m-p['u'])
            byCoverage.setdefault(frozenset(x['indices']),i)
        maximal=[q for q in byCoverage if not any(q<r for r in byCoverage)]
        wins=set().union(*maximal)
        assert wins=={r['j']for r in scripts}
        cover=next(c for j in range(1,len(maximal)+1)for c in combinations(maximal,j)
                   if set().union(*c)==wins)
        # This subset minimizes the set cover. Check separately whether
        # the representative landing programs admit this much legal play.
        sample={tuple(map(tuple,arm[byCoverage[c]]['steps'])):sorted(c) for c in cover}
        w=[p['bag'][j]for j in sorted(wins)]
        output.append(dict(first=key,patterns=len(arm),uniqueSets=len(byCoverage),maximal=len(maximal),
                           cover=[byCoverage[c]for c in cover],coverValue=value(sample,p['bag']),
                           capacity=len(wins),overlap=len(union&wins),firstLetters=Counter(x[0]for x in w),
                           special=[x for x in w if key=='3/1/8/2'and x[0]!='T']))
        union.update(wins)
    assert len(union)==case['reachable']
    return output

def summary(a):
    b=[x for x in a if x['legal']]
    def count(test):return sum(test(x)for x in b)
    def states(xs):return len({(x['i'],x['t'])for x in xs})
    def games(xs):return len({x['i']for x in xs})
    # Drop a lottery only after fixing the actual action. If none of the
    # remaining tapes can still win, the decision itself killed the last chance.
    different=[]
    for x in b:
        change=Fraction(0)
        loss=Fraction(0)
        for v in x['along']:
            loss+=Fraction(v['before']-v['choice'],v['total'])
            change+=Fraction(v['after'],v['next'])-Fraction(v['choice'],v['total'])
        if x['outcome']=='late':loss+=1
        assert Fraction(x['legal'],x['worlds'])-loss+change==int(x['outcome']=='finish')
        if loss:different.append([x['i'],x['t'],x['L'],str(loss),x['outcome']])
    return dict(n=len(a),games=games(a),states=states(a),positive=len(b),positiveGames=games(b),positiveStates=states(b),
                actualSolvable=count(lambda x:x['deepest']>=0),outcome=Counter(x['outcome']for x in a),
                information=count(lambda x:x['legal']<x['reachable']),
                firstConflict=count(lambda x:x['oracleFirst']<x['reachable']),
                laterConflict=count(lambda x:x['legal']<x['oracleFirst']),
                firstLoss=count(lambda x:x['wideFirst']<x['legal']),
                lateBranch=count(lambda x:x['fixed']<x['legal']),
                multiple=count(lambda x:x['single']<x['legal']),losses=different)

def analyze(folder):
    panel=list(map(json.loads,(folder/'all.jsonl').read_text().splitlines()))
    e=json.loads((folder/'cases.json').read_bytes())
    relaxed=parse(folder/'relaxed.txt')
    cases={}
    for x in e:
        k=x['name']+str(x['t'])
        if k not in ('Wide147','Flux150','Panel33176'):continue
        cases[k]=dict(arms=certificate(x),noMotion=exposure(x,relaxed[k]))
    a=e[0]
    assert sum(x['capacity']for x in cases['Wide147']['arms'])==a['reachable']==162
    assert a['best']==82 and a['chosen']==80
    groups={str(n):summary([x for x in panel if x['L']-x['g']==n])for n in range(3)}
    total=summary(panel)
    assert total['n']==827 and total['actualSolvable']==147
    return dict(endings=cases,panel=groups,overall=total)
if __name__=='__main__':print(json.dumps(analyze(Path(sys.argv[1])),indent=2))
