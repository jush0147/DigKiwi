"""Run from isolated window_code. Keep the old selection fixed, add the one missing edge."""
import os,sys
os.chdir('target/ref/research/window_code')
sys.path.insert(0,os.getcwd())
from graph import *
from extra import jobs
data=list(map(json.loads,open('target/rows')))
selected=list(map(int,open('subset.txt')))
cover=0
for i in selected: cover|=graph(usable(data[i]))
print('original 89 after support correction',cover.bit_count(),'missing',verify(cover))
assert cover.bit_count()==198126
assert ['59L','95L'] in verify(cover)
z=usable(data[539])
for m in ['59L','95L']:
    k=labels.index(m)
    print(539,m,[b for i,b in enumerate(collect(data[539])[0]) if (z[k]>>i)&1])
cover|=graph(z)
missing=verify(cover)
assert cover.bit_count()==198127
print('with 539',cover.bit_count(),'missing',missing)
assert all(not graph(usable(a))&~cover for a in data)
assert sorted(missing)==sorted([m,k] for *_,m,k in jobs if [m,k] not in [['32J','32O'],['41L','41Z']])
with open('target/add') as f:
    for i,(r,h,t,m,k) in enumerate(jobs):
        winners=[]
        for label in [m,k]:
            idx,root,msg,n,calls,s=json.loads(next(f))
            assert (idx,root,msg)==(i,r,label) and 0<max(s.values())<=n
            winners.append({b for b,v in s.items() if v==max(s.values())})
        assert winners[0].isdisjoint(winners[1])
        a,b=sorted((labels.index(m),labels.index(k)))
        cover|=1<<(630*b+a)
        print(m,k,*[len(z) for z in winners])
    assert not f.read()
assert not verify(cover)
print('total',cover.bit_count())
