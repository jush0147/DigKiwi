"""Backward induction with the *public* filtration, on all 7! new bags."""
from collections import Counter, defaultdict
from itertools import groupby
from math import factorial
from group import bags,group
from pathlib import Path
import json,numpy as np,sys,gzip

A,B,C=4,2,1   # earliest seventh, nine by 12, nine by 13
N=len(bags)
def mask(x):
    return np.unpackbits(np.frombuffer(x.to_bytes(N//8,'little'),np.uint8),bitorder='little')
os=np.array([v[:2]=='OS' for v in bags],dtype=np.uint8)
idx=np.arange(N)
old=json.load(gzip.open('../o_choice/results/reversal-routes.json.gz'))['tests']
stem=tuple(map(tuple,old[0]['route'][:7]))
legacy=defaultdict(int)
for v in old:
    assert tuple(map(tuple,v['route'][:7]))==stem
    legacy[tuple(map(tuple,v['route']))]|=group(v['bag'][:3])

def read(folder,upper):
    table=defaultdict(lambda:np.zeros(N,np.uint8))
    frozen=np.zeros(N,np.uint8)
    records=[]
    stats=Counter()
    with open(folder/'unique') as paths,open(folder/'keys') as keys:
        for line,k in zip(paths,keys,strict=True):
            path,x=json.loads(line)
            key=tuple(map(tuple,path[:7]))
            digs=[i+1 for i,v in enumerate(path)if v[3]==-1]
            live=mask(int(x,16))
            f=(digs[6]==9+os).astype(np.uint8)*A
            assert not np.any((digs[6]<9+os)&live)
            if len(digs)==9:
                f|=C
                if digs[-1]<=12:f|=B
            else: assert np.all(f[live>0]==A)
            stats['upper']+=1
            if k.strip()=='null':
                stats['rejected']+=1
                if not upper:continue
            else: stats['replayed']+=1
            # Encode which of the five nonzero utility vectors are available.
            table[key]|=(live<<f)
            match=legacy.get(tuple(map(tuple,path[:digs[6]])),0)&int(x,16)
            if match:frozen|=mask(match)<<f
            if not upper:records.append((key,path,int(x,16),k,match))
    assert np.all(frozen&(1<<A))
    return table,records,dict(stats),frozen

def levels(keys):
    # Equal shorter prefixes are contiguous after sorting.
    tree=[]
    for j in range(6,-1,-1):
        nodes=[];lo=0
        for k,group in groupby(keys,key=lambda v:v[:j]):
            n=sum(1 for v in group)
            nodes.append((k,lo,lo+n))
            lo+=n
        tree.append(nodes)
        keys=[k for k,_,_ in nodes]
    return tree

def count(x):
    a=x&A>0;b=x&B>0;c=x&C>0
    return [int(v.sum()) for v in [a,b,c,a&b,a&c]]
def evaluate(table,tree,w,info,protect=None):
    assert len(info)==7 and list(info)==sorted(info) and len(table)<65536
    assert protect is None or w[0]==1

    # t=7 reveals six letters. Infer the last one and solve each bag exactly.
    score=np.array([sum(b*f for b,f in zip(w,[bool(z&A),bool(z&B),bool(z&C)])) for z in range(8)],np.int64)
    assert len(set(score))==8
    lookup=np.array([max((0,*(j for j in range(8) if i>>j&1)),key=lambda x:score[x]) for i in range(256)],np.uint8)
    flags=lookup[table]
    choices=[]
    for nodes,n in zip(tree,info[::-1]):
        g=factorial(7-n)
        nxt=np.empty((len(nodes),N),np.uint8)
        parents=np.empty((len(nodes),N),np.uint16)
        for j,(_,lo,hi) in enumerate(nodes):
            if hi==lo+1:
                parents[j]=lo
                nxt[j]=flags[lo]
            else:
                cost=score[flags[lo:hi]]
                if protect is not None:
                    # B implies C. The B,C,A leaf choice already maximizes
                    # both matches for a fixed stem, before comparing stems.
                    matches=flags[lo:hi]&protect
                    cost+=((matches&B>0).astype(np.int64)+(matches&C>0))*(N+1)**3
                total=cost.reshape(hi-lo,-1,g).sum(axis=2)
                best=lo+np.repeat(total.argmax(axis=0),g)
                parents[j]=best
                nxt[j]=flags[best,idx]
        choices.append(parents)
        flags=nxt
    which=np.zeros(N,np.uint16)
    for c in reversed(choices):which=c[which,idx]
    assert np.all(flags[0]==lookup[table[which,idx]])
    return flags[0],which

public=(0,0,1,2,3,4,5)
oracle=(6,)*7
m=N+1
weights={'ABC':(m*m,m,1),'ACB':(m*m,1,m),'BCA':(1,m*m,m),'CBA':(1,m,m*m)}
def describe(f,ref):
    def lost(g,h):
        return [int(((g&b>0)&(h&b==0)).sum())for b in (B,C)]
    return dict(counts=count(f),lost=lost(ref,f),gained=lost(f,ref))

def run(d,upper):
    data,records,stats,frozen=read(d,upper)
    keys=sorted(data)
    val=np.stack([data[k] for k in keys])
    tree=levels(keys)
    results={}
    witnesses={}
    def collect(name,w='BCA',info=public,fix=0,save=True,protect=None):
        ks=keys;v=val;tr=tree
        if name=='previous':
            v=frozen[None,:];ks=[stem];tr=levels(ks)
        elif fix:
            ks=[k for k in keys if k[:fix]==stem[:fix]]
            v=np.stack([data[k]for k in ks])
            tr=levels(ks)
        f,ix=evaluate(v,tr,weights[w],info,protect)
        if protect is not None:assert not np.any((f&protect&3)!=(protect&3))
        results[name]=describe(f,f if name=='fixed7' else ref)
        if not upper and save:
            assert all(x<=y for x,y in zip(info,public))
            witnesses[name]=(f,[ks[i]for i in ix])
        return f
    ref=collect('fixed7',fix=7)
    collect('previous')
    collect('fixed7_early',w='ABC',fix=7)
    for j in (4,5,6):collect('fixed'+str(j),fix=j)
    for mode in ('ABC','ACB','BCA','CBA'):
        collect(mode,mode,save=mode in ('ABC','BCA'))
        collect('oracle_'+mode,mode,oracle,save=False)
    collect('safe',protect=ref)
    collect('safeC','CBA',protect=ref,save=False)
    # How many previews matter to *choosing* the stem?
    for j in range(6):
        for w in ('BCA','CBA'):
            collect('cap'+str(j)+w,w,tuple(min(i,j)for i in public),save=False)
    for j in range(1,5):
        collect('extra'+str(j),info=tuple(min(6,max(0,i-1+j))for i in range(7)),save=False)
    assert results['ABC']['counts'][:3]==results['ACB']['counts'][:3]
    assert results['BCA']['counts'][:3]==results['CBA']['counts'][:3]
    if not upper:export(d,records,witnesses)
    return dict(stats=stats,stems=len(keys),objectives=results),ref

def export(d,records,witnesses):
    # One set of matched leaf actions per winning bag. Zero-credit bags
    # receive the same legal first seven placements, with no extension.
    from csv import writer
    routes={}
    plans={}
    for name,(f,ks) in witnesses.items():
        need=defaultdict(int)
        for i,(k,s)in enumerate(zip(ks,f)):
            need[k,int(s),int(os[i])]|=1<<i
        assignment=[None]*N
        for key,path,x,k,match in records:
            if name=='previous':x=match
            times=[i+1 for i,v in enumerate(path)if v[3]==-1]
            for z in (0,1):
                s=(A if times[6]==9+z else 0)
                if len(times)==9:s|=C|(B if len(path)==12 else 0)
                for code in (s,0):
                    tag=(key,code,z)
                    if tag not in need:continue
                    bits=need[tag]&(x if code else (1<<N)-1)
                    if not bits:continue
                    need[tag]^=bits
                    p=tuple(map(tuple,path)) if code else key
                    if p not in routes:routes[p]=(len(routes),json.loads(k)[:len(p)])
                    while bits:
                        bit=bits&-bits
                        assignment[bit.bit_length()-1]=routes[p][0]
                        bits^=bit
        assert None not in assignment and not any(need.values())
        plans[name]=assignment
    with open(d/'policies.csv','w') as file:
        out=writer(file,lineterminator='\n')
        out.writerow(['bag',*plans])
        out.writerows(zip(bags,*plans.values(),strict=True))
    (d/'routes.json').write_text(json.dumps([dict(path=p,keys=k)for p,(i,k)in routes.items()],separators=(',',':'))+'\n')

if __name__=='__main__':
    d=Path(sys.argv[1])
    upper,ref=run(d,True)
    lower,ref2=run(d,False)
    assert np.array_equal(ref,ref2)
    for k,v in upper['objectives'].items():
        assert v['counts'][:3]==lower['objectives'][k]['counts'][:3],(k,v,lower['objectives'][k])
    print(json.dumps(dict(upper=upper['stems'],**lower),indent=2))
