"""Regress the full set of nonempty reply signatures, then the lower/upper values."""
from value import *
import csv
from fractions import Fraction as F
def rows(path):
    with open(path) as f:
        yield from map(json.loads,f)
def inspect(check):
    with open('target/comparison.csv','w') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['source','root','g','den','direct','exact','free','triggers','plans','possible_direct','possible_exact','possible_free','geometric_queries','validated','eager'])
        groups=defaultdict(Counter)
        paths=['both','prior','drop','lazy','free']+(['eager'] if check else [])
        for i,(a,old,lo,z,hi,*rest) in enumerate(zip_longest(*(rows('target/'+k) for k in paths))):
            assert a['id']==old['id']==lo['id']==z['id']==hi['id']
            tag='dev' if i<1058 else 'trial'
            assert normalized(old)==z['table'] and old['actual']==z['actual']
            if check:
                assert rest[0]['id']==a['id'] and rest[0]['table']==z['table']
            slots=len(a['holes'])+1
            den,exact,b=pay(a,z,[(1<<slots)-1])
            _,low,_=pay(a,lo,[(1<<slots)-1])
            _,high,_=pay(a,hi,[(1<<slots)-1])
            assert low[0]<=exact[0]<=high[0]
            def choices(o):
                return {(key,entry[0]) for key,bs in o['table'].items() for row in bs for entry in row}
            small,ok,big=map(choices,[lo,z,hi])
            assert small<=ok<=big
            # j=-1 is counted separately from slots for P.
            small,ok,big=[sum(j!=-1 for k,j in s) for s in [small,ok,big]]
            trig=z['stat'][0]
            assert trig==len(old['old'])
            eager=rest[0]['stat'][2] if check else 0
            geom,special=z['stat'][1:3]
            plans=trig*slots
            w.writerow([tag,a['id'],slots-1,den,low[0],exact[0],high[0],trig,plans,small,ok,big,geom,special,eager])
            for k in [tag,'all']:
                c=groups[k]
                c.update(dict(N=1,triggers=trig,plans=plans,direct=small,exact=ok,free=big,
                              low_pos=low[0]>0,positive=exact[0]>0,high_pos=high[0]>0,
                              tight=low==high,tight_pos=low==high and low[0]>0,
                              equal_low=low==exact,equal_high=high==exact,
                              no_closure=special==0,geometric=geom,validated=special,eager=eager))
    for k,c in groups.items():
        print(k)
        for key,v in c.items():print(' ',key,v)
        print('  pruned %.5f%% direct %.5f%% of surviving upper candidates'%(100-100*c['free']/c['plans'],100*c['direct']/c['free']))
        if check:print('  validation ratio %.6f%%'%(100*c['validated']/c['eager']))
    assert groups['all']['N']==1842
if __name__=='__main__':inspect('--partial' not in sys.argv)
