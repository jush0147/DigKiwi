"""Compare direct and joint old-deadline search, including every full decision prefix."""
import json,lzma
P='IJLOSTZ'
total=0
for i,(raw,data) in enumerate(zip(open('target/rescues'),lzma.open('evidence/table.xz'),strict=True)):
    found=set((tuple(h),q,b)for h,q,b in json.loads(raw))
    expected=set()
    for h,rows in json.loads(data)['table']:
        for (x,q,*rest),mask in rows:
            if x==10:
                for b in range(2):
                    if mask>>b&1:expected.add((tuple(h),P[q] if q<7 else '*',b))
    assert found==expected,(i,len(found),len(expected),list(found^expected)[:2])
    total+=len(found)
assert i==1841
print('direct move check, roots and exact old marks',i+1,total)
