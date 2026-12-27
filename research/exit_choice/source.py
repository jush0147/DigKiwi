"""Unfiltered qualifying late roots. All words come from publicly known bag usage."""
import sys,itertools,collections,json,lzma
sys.path.insert(0,'../handoff')
from roots import cases,info,height,dump,prefix,run

P='IJLOSTZ'
def words(seen,n):
    if not n:yield '';return
    for p in P:
        if p not in seen:
            for w in words((seen+p) if len(seen)<6 else '',n-1):yield p+w
def inputs():
    for i,(z,g,L,k) in enumerate(cases()):
        if z['r']!=z['left'] or z['r']>5:continue
        for s in range(L[k-1][1],z['id'][2]):
            a=info(g[s]['observation'])
            if a['left'] not in [5,6]:continue
            assert a['left']==len(a['holes']) and a['hold']
            j=(s+7)%7
            seen=a['tape'][-j:] if j else ''
            assert len(set(seen))==len(seen)
            a.update(id=z['id'][:2]+[s],cut=i,cross=a['left']-z['r'],seen=seen,words=list(words(seen,a['left']-4)))
            assert 0<len(a['words'])<=42
            yield a,g
def read(path):
    return map(json.loads,open('target/'+path))
if __name__=='__main__':
    c=collections.Counter()
    with open('target/input','w') as f:
        for x,g in inputs():
            dump(f,x)
            c[x['left'],x['cross']]+=1
            if height(x["b"])+x["left"]>11:print(x)
    print(sorted(c.items()))
