"""Direct Python check of every stratum-preserving checkpoint split at turn 71."""
from check import *
from itertools import permutations,product
from collections import Counter
h,ts,end=load(here/'data','u')
t=ts[71]
assert t['mask'].bit_count()==6
rows=t['panel'][0]
counts=Counter()
totals=[0]*10
seen=set()
for groups in product(*(permutations(range(i,16,6)) for i in range(6))):
    ids=[groups[i%6][i//6] for i in range(16)]
    key=tuple(tuple(sorted(ids[:n])) for n in (2,4,8))
    if key in seen:continue
    seen.add(key)
    inp=[dict(r,scores=[r['scores'][i] for i in ids]) for r in rows]
    a,b=rerun(inp,True),pair_rows(inp)
    counts[(best(a)['root'],best(b)['root'])]+=1
    for z,arm in enumerate([a,b]):
        ids_kept={r['root']:r for r in arm}
        champ=ids_kept[best(rows)['root']]
        totals[5*z]+=sum(len(r['scores']) for r in arm)
        if champ['dropped']:
            totals[5*z+{2:1,4:2,8:3}[len(champ['scores'])]]+=1
        picked=best(arm)['root']
        totals[5*z+4]+=next(r['ranking'] for r in rows if r['root']==picked)-best(rows)['ranking']
with (here/'strata-stress.csv').open() as f:
    known=next(r for r in csv.reader(f) if r[0]=='71')
assert list(map(int,known[2:]))==[len(seen)]+totals
print(len(seen),counts,totals)
