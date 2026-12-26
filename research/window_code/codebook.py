"""Verify all 630 choose 2 incompatibilities and output counts for the compact old subfamily."""
from graph import graph,labels,usable,verify
from extra import jobs
import json

selected=[int(v) for v in open('subset.txt')]
data=list(map(json.loads,open('target/rows')))
covered=0
for i in selected:
    new=graph(usable(data[i]))
    print(i,(new&~covered).bit_count())
    covered|=new
assert covered.bit_count()==198125
assert sorted(verify(covered))==sorted([m,k]for _,_,_,m,k in jobs)
print('old subset',len(selected),covered.bit_count())
assert all(not graph(usable(a))&~covered for a in data)
with open('extra.jsonl') as f:
    for i,(r,h,t,m,k) in enumerate(jobs):
        winners=[]
        for label in [m,k]:
            idx,root,msg,n,calls,s=json.loads(next(f))
            assert (idx,root,msg)==(i,r,label) and 0<max(s.values())<=n
            winners.append({b for b,v in s.items() if v==max(s.values())})
        assert winners[0].isdisjoint(winners[1])
        a,b=sorted((labels.index(m),labels.index(k)))
        covered|=1<<(630*b+a)
        print(m,k,*[len(z) for z in winners])
    assert not f.read()
assert not verify(covered)
print('total',covered.bit_count())
