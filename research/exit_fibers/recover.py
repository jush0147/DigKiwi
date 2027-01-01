"""Reconstruct the panel by decision layers in Python.

Keep all actions and all observation splits until R is cleared. The only
terminals are the recorded post-R masks. Also test the exploratory option
of asking a new yes/no question at each lock, and delayed exact access.
"""
from readout import allgames,write
from collections import Counter,defaultdict
from functools import cache
from itertools import combinations
import numpy as np
from pathlib import Path
import sys,json
sys.path.insert(0,'../hidden_price')
from validate import words,holes,weight,replay

bits=[1<<i for i in range(10)]
single=np.array(bits)
edges=sorted(x+y for x,y in combinations(bits,2))
wt=[sum(weight(i)for i in range(10)if x>>i&1)for x in range(1024)]
static=np.arange(512)
pairs=np.array(edges)
names=['full','cut']+['k'+str(j)for j in range(1,10)]+['repeat2','repeat3','atR','oneEarlier']
B=len(names)
size=B+512+45

@cache
def subs(x):
    return tuple(a for a in range(x+1)if a&x==a)
def convolution(a,b,M):
    return {m:max(a[v]+b[m^v]for v in subs(m))for m in subs(M)}
def linear(a,M):
    return sum(a[x]for x in bits if M&x)==a[M]
def reveal_value(rows,j,g):
    M=0
    for r in rows:M|=r['mask']
    active=subs(M)
    # Value vectors are indexed by the actual set of s still possible.
    def solve(rows,j):
        if len(rows)==1:
            pay={m:wt[m&rows[0]['mask']]for m in active}
            return [pay]*5
        actions=defaultdict(lambda:defaultdict(list))
        for r in rows:
            k=r['stem'][j]
            actions[k][r['w'][:j+1]].append(r)
        opts=[]
        for by_w in actions.values():
            children=[solve(x,j+1)for x in by_w.values()]
            opts.append(children[0]if len(children)==1 else
                [{m:sum(x[h][m]for x in children)for m in active}for h in range(5)])
        # A single move for each signal. Subsequent turns can use the
        # previously learned signal and the next legally revealed letter.
        vs=[{m:max(a[h][m]for a in opts)for m in active}for h in range(5)]
        if not linear(vs[1],M):vs[1]=convolution(vs[1],vs[1],M)
        if not linear(vs[2],M):
            b=convolution(vs[2],vs[2],M)
            vs[2]=b if linear(b,M)else convolution(vs[2],b,M)
        dug=sum(k&31==0 for k in rows[0]['stem'][:j])
        for index in [3,4]:
            if dug>=g-(index-3):
                f=vs[index]
                vs[index]={m:sum(f[x]for x in bits if x&m)for m in active}
        return vs
    a,b,c,d,e=solve(rows,j)
    v=np.zeros(1024,dtype=np.int64)
    for m,s in a.items():v[m]=s
    full=sum(v[single])
    out=np.full(size,full,dtype=np.int64)
    if full!=a[M]:
        out[1]=max(a[x&M]+a[M&~x]for x in [2**k-1 for k in range(1,10)])
        old=a
        for i in range(2,11):
            out[i]=old[M]
            if old[M]==full:break
            old=convolution(a,old,M)
        out[11:15]=[b[M],c[M],d[M],e[M]]
        out[B:B+512]=v[M&static]+v[M&~static]
        low=pairs&-pairs
        out[B+512:]=full+v[M&pairs]-v[M&low]-v[M&(pairs^low)]
    R=rows[0]['R']
    return out*(272*weight(R)//(18-weight(R)))

def backup(r):
    root={}
    def solve(rows,j):
        if rows and j==rows[0]['jS']:return reveal_value(rows,j,r['g'])
        by_action=defaultdict(lambda:defaultdict(list))
        for row in rows:
            label=row['w'][:j+1],row['R']if j+1>=row['jR']else -1
            by_action[row['stem'][j]][label].append(row)
        best=np.zeros(size,dtype=np.int64)
        for k,groups in by_action.items():
            v=sum(solve(child,j+1)for child in groups.values())
            if j==0:root[k]=dict(zip(names,map(int,v)))
            np.maximum(best,v,out=best)
        return best
    v=solve(r['items'],0)
    result=dict(zip(names,map(int,v)))
    for m,z in r['head']:
        assert z=={k:root[m][k]for k in z}
    assert len(root)==len(r['head'])
    for k in names[:11]:assert r[k]==result[k]
    assert list(v[B:B+512])==(r['fixed']or [0]*512)
    assert sorted(r['edges'])==[e for e,s in zip(edges,v[B+512:])if s<v[0]]
    assert result['k2']<=result['repeat2']<=result['repeat3']<=result['full']
    assert result['k1']<=result['atR']<=result['oneEarlier']<=result['full']
    return {k:result[k]for k in names[11:]}

def run(out):
    rows=[]
    tot=Counter()
    for i,tr,end,data in allgames():
        q,h={},{}
        trace=[(r['observation'],r['decision']['inputs'])for r in tr if r['decision']['action']=='play']
        tot['starts']+=1
        tot['locks']+=replay(trace,100-end['cleared'],q,h)
        assert all(h[k]!=h[k-1]for k in range(1,len(h)))
        assert all(len(set(q[k]for k in range(j,min(j+7,len(q)))))==min(7,len(q)-j)for j in range(0,len(q),7))
        for v in data:
            a=trace[v['t']][0]
            allowed=set(words(a))
            last=holes(a)[v['g']-1]
            assert len(allowed)*(18-weight(last))*272==v['unit']
            for z in v['items']:
                assert z['R']!=last and z['w']in allowed and not(z['mask']>>z['R']&1)
            vals=backup(v)
            rows.append(dict(i=i,t=v['t'],unit=v['unit'],full=v['full'],**vals))
            tot['contexts']+=sum(v['hist'])
            tot['queries']+=1
        if (i+1)%16==0:print(i+1,file=sys.stderr,flush=True)
    write(out/'extensions.csv',rows)
    extra={k:dict(total=sum(r[k]/r['unit']for r in rows),loss=sum(r[k]!=r['full']for r in rows),
      starts=len(set(r['i']for r in rows if r[k]!=r['full'])))for k in names[11:]}
    print(json.dumps(dict(checked=tot,more=extra),indent=2))
if __name__=='__main__':run(Path(sys.argv[1]))
