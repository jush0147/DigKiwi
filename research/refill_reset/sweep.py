"""Conditional census. Hold both bags and first six locks fixed, vary holes 7..9."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from collections import Counter
from cases import *

MODES=((1,'flow'),(2,'flow'),(8,'flow'),(8,'reload'),(8,'erase'),(8,'both'))
def inputs(tag):
    last=int(CASES[tag][1][5])
    return [[a,b,c]for a,b,c in product(range(10),repeat=3)if a!=last and a!=b and b!=c]

def score(row):
    assert not row[-1]['upper']
    best=[0]*len(MODES)
    upper=0
    ranking=sorted(((union(d.values()).bit_count(),key[2],d)for key,d in jobs([row])),reverse=True)
    for bound,z,data in ranking:
        upper=max(upper,bound)
        if bound<=min(best):break
        tree=Tree(data)
        for i,(m,mode)in enumerate(MODES):
            if i and best[0]==bound:
                best=[max(v,bound)for v in best]
                break
            if bound<=best[i]:continue
            best[i]=max(best[i],sizes(tree.solve(m,mode))[0])
    a,b,c,d,e,f=best
    assert a<=b<=c<=upper and a<=f<=min(d,e)<=max(d,e)<=c
    return [upper,*best]

def solve(task):
    tag,i=task
    items=inputs(tag)[i:i+6]
    requests=[]
    for j,holes in enumerate(items,i):
        q=request(tag)
        q[1]=j
        q[5]=holes
        requests.append(q)
    rows=run('../sixth_preview/target/release/sixth-preview',requests)
    return [[tag,i+k,h,*score(r)]for k,(h,r) in enumerate(zip(items,rows,strict=True))]

def summary(rows):
    for tag in CASES:
        part=[r for r in rows if r[0]==tag]
        assert [r[2]for r in part]==inputs(tag) and len(part)==729
        assert all(r[1]==i for i,r in enumerate(part))
        print(tag,'positive',sum(r[3]>0 for r in part))
        for j,label in [(3,'oracle minus flow'),(4,'no memory'),(5,'one bit'),(7,'reload'),(8,'erase'),(9,'both')]:
            counter=Counter(abs(r[j]-r[6]) for r in part)
            print(label,sorted(counter.items()))
        print('flagged',[(r[1],r[2],r[6:])for r in part if r[6]!=r[9]][:10])
        original,=[r for r in part if r[2]==request(tag)[5]]
        f={(mode,m):int(v[0],16).bit_count()for mode,m,v in read(tag+'-global')}
        assert original[4:]==[f[mode,m]for m,mode in MODES]
if __name__=='__main__':
    if sys.argv[1]=='full':
        with ProcessPoolExecutor(4)as pool,open('target/census','w') as f:
            for batch in pool.map(solve,[(tag,i)for tag in CASES for i in range(0,729,6)]):
                for r in batch:print(json.dumps(r,separators=(',',':')),file=f)
                f.flush()
    summary(list(read('census')))
