"""Re-score the selected encodings on the historical path file, without menu values."""
import csv,sys
from itertools import combinations
from model import *
from dictionary import key
sys.path.insert(0,'../one_spare')
from score import data,value

def joint(q):
    assigned={}
    with open(f'target/plan{q}') as f:
        step,tables=map(int,next(f).split())
        for j,line in enumerate(f):
            ids,cells=line.split('|')
            table=[int(x,16) for x in cells.split()]
            assert len(table)<=q and union(table)==sum(table)==ALL
            for i in map(int,ids.split()):
                assert i not in assigned and accepts(F[i],table)
                assigned[i]=table
    assert j+1==tables and assigned.keys()==F.keys()
    print('joint',q,'tables',tables,'step',step)
    return assigned

def main():
    assert len(set(json.dumps(r[1:]) for r in cases))==len(cases)==1842
    plans=[joint(q) for q in (12,16)]
    selectors=list(map(json.loads,open('target/ytables')))
    for q,kind,tables,lookup in selectors:
        assert set(lookup)=={key(kind,i) for i in Y}
        assert all(len(t)==q and sum(t)==union(t)==1023 for t in tables)
        assert set(lookup.values())==set(range(len(tables)))
    print('y selectors',len(selectors))
    rows=csv.DictReader(open('../one_spare/evidence/values.csv'))
    checked=Counter()
    clash={}
    for i,(case,r,row) in enumerate(zip(cases,read('paths'),rows,strict=True)):
        assert case[0]==r[0] and int(row['idx'])==i
        m,words,us,tree=data(case,r,'spare')
        live=int(row['spare_live'])
        @cache
        def val(b):
            return value(tree,us,b)
        assert (live>0)==bool(tree)
        assert (i in F)==(val(m)<live)
        assert (i in Y)==(sum(val(m&(1023<<(10*x))) for x in range(10))<live)
        if tree:
            assert sum(val(1<<k) for k in bits(m))==live
        if i in F:
            for plan in plans:
                assert sum(val(cell&m) for cell in plan[i])==live
                checked['joint']+=1
        if i in Y:
            for q,kind,tables,lookup in selectors:
                t=tables[lookup[key(kind,i)]]
                assert sum(val(m&(cell<<(10*x))) for cell in t for x in range(10))==live
                checked['y']+=1
        # A human-size lower bound for prefix 68, including the losing numerators.
        if i in [115,1500,1561]:
            for y,z in combinations(range(10),2):
                for x in range(10):
                    a=1<<(10*x+y)
                    b=1<<(10*x+z)
                    if m&a and m&b and val(a|b)<val(a)+val(b):
                        clash.setdefault((y,z),(i,x,val(a),val(b),val(a|b)))
                        break
        checked['roots']+=1
        checked['distinct cells']+=val.cache_info().currsize
    assert set(combinations(range(10),2))-clash.keys()=={(1,7)}
    print('counts',sorted(checked.items()))
    print('prefix 68 only y=1 and 7 may merge')
    with open('target/prefix','w') as out:
        for (y,z),v in sorted(clash.items()):print(y,z,*v,file=out)
if __name__=='__main__':main()
