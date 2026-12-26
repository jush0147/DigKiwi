"""Generate relative masks from the repository minos. No duplicate geometries."""
import json
rules=json.load(open('../../support/guideline.json'))['minos']
for p in 'IJLOSTZ':
    w,c=rules[p]['width'],rules[p]['coords']
    seen=set()
    for d in range(4):
        for x in range(-w,10):
            if all(0<=j+x<10 for i,j in c):
                y=min(i for i,j in c)
                v=sum(1<<((i-y)*10+j+x) for i,j in c)
                if v not in seen:
                    print('add(%s,%suLL);'%('IJLOSTZ'.index(p),v))
                    seen.add(v)
        c=[(w-1-j,i) for i,j in c]
