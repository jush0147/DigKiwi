"""Development cohort only. Recreate the native-comparison subset and three exhibits."""
from collections import defaultdict
import json
from itertools import zip_longest
from measure import process
from relax import solve
from contextlib import redirect_stdout
import io

ids=set('12.50 14.156 20.137 23.37 23.123 25.161 27.34 29.129 41.68 51.119 56.155 96.67 118.69'.split())
def load():
    found={}
    with open('target/roots') as left, open('target/results') as right,open('target/key','w') as q,open('target/want','w') as a:
        for l,r in zip_longest(left,right):
            u=json.loads(l)
            k=u['id'].removeprefix('fresh.')
            if k in ids:
                q.write(l)
                a.write(r)
                v=json.loads(r)
                assert u['id']==v['id']
                found[k]=u,v
    assert set(found)==ids
    return found

data=load()
def case(k):
    u,z=data[k]
    print(u)
    print('trigger classes',len(z['old']),'observed representative',z['actual'])
    return u,z
u,z=case('51.119')
s=process(u,z)
print(s)
assert s['den']==112 and s['all']==s['blind']==50 and s['no_voluntary']==0
assert {(a,b,j,f,k) for a,b,j,f,k,*_ in z['hits']}=={('l!','Hrrr<!',1,False,'Z')}
with redirect_stdout(io.StringIO()):
    geo=solve((883,33),'7145','LSIJZTO')
assert {(x,q) for a,b,j,f,k,q,x,r,p in z['hits']}==geo[1]
for a,b,j,f,k,q,x,r,p in z['hits']:print(q,x,a+p)

u,z=case('12.50')
hits=[h for h in z['hits'] if h[6]==5 and h[5]=='T' and h[0]=='Hl!']
assert {(h[1],h[2],h[3]) for h in hits}=={('lll<l!',1,False),('lll<l!',3,True)}
for h in hits:print(h)

u,z=case('14.156')
cover=defaultdict(set)
for a,b,j,f,k,q,x,r,p in z['hits']:
    if (a,x,q)==('Hrrrr!',5,'S'):
        cover[b].add(r)
        print(b,r,p)
for b,rs in sorted(cover.items()):print(b,''.join(sorted(rs)))
assert set.union(*cover.values())==set('JLTZ') and max(map(len,cover.values()))==3
