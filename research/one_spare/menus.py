"""Backward calculation of common maximizers over every subset of (x,y)."""
from score import *

def maximal(seq):
    z=[]
    for s in sorted(set(seq),key=lambda x:(-x.bit_count(),x)):
        if s and all(s&v!=s for v in z):z.append(s)
    return tuple(z)

def meet(fs,m):
    z=(m,)
    for a in fs:
        z=maximal(i&j for i in z for j in a)
    return z

def count_vec(masks):
    masks=tuple(masks)
    return [sum(m>>k&1 for m in masks) for k in range(100)]
def maximum(options,m):
    # All children are alternatives, each carrying a vector and a family.
    best=list(map(max,zip(*(a for a,f in options))))
    out=[]
    for a,f in options:
        keep=m^sum(1<<i for i,(x,y) in enumerate(zip(a,best)) if x<y)
        out.extend(q&keep for q in f)
    return best,maximal(out)
def chance(options,m):
    return list(map(sum,zip(*(a for a,f in options)))),meet([f for a,f in options],m)

def envelope(tree,us,m):
    if not tree:return [0]*100,(m,)
    root=[]
    for a,sub in tree.items():
        draws=[]
        for uu in us:
            choices=[]
            for routes in sub.values():
                support=[union(s[i] for s in routes.values()) for i in uu]
                fs=[maximal((m^z)|s[i] for s in routes.values()) for i,z in zip(uu,support)]
                choices.append((count_vec(support),meet(fs,m)))
            draws.append(maximum(choices,m))
        root.append(chance(draws,m))
    return maximum(root,m)

def solve(f,m):
    # Remove redundant demand points when every option covering i also covers j.
    fv=maximal(b&m for b in f)
    sets={sum(1<<j for j,z in enumerate(fv) if z>>i&1) for i in bits(m)}
    minimal=sorted(s for s in sets if not any(s!=b and s&b==b for b in sets))
    assert all(minimal)
    @cache
    def opt(left):
        if not left:return ()
        z=min(left,key=int.bit_count)
        return min(((j,)+opt(tuple(v for v in left if not v>>j&1)) for j in bits(z)),key=len)
    return tuple(fv[i] for i in opt(tuple(minimal)))

def messages(f,m):
    # The same class of y must be serviceable for each x separately.
    z=[]
    for x in range(10):
        u=m>>(10*x)&1023
        z.append(maximal((1023^u)|(v>>(10*x)&1023) for v in f))
    varying=max(len(solve(a,1023)) for a in z)
    return varying,solve(meet(z,1023),1023)

def main():
    vals=list(csv.DictReader(open('target/values.csv')))
    counts=Counter()
    with open('target/menus','w') as out:
        for i,case,res in roots():
            if not res[-1]:continue
            m,words,us,tree=data(case,res,'spare')
            best,f=envelope(tree,us,m)
            assert union(f)==m
            assert sum(a*b for a,b in zip(best,w))==int(vals[i]['spare_live'])
            cover=solve(f,m)
            varying,labels=messages(f,m)
            assert (len(cover)==1)==(vals[i]['spare_live']==vals[i]['spare_fixed'])
            assert (varying==1)==(len(labels)==1)==(vals[i]['spare_live']==vals[i]['spare_x'])
            counts['cells',len(cover)]+=1
            counts['varying',varying]+=1
            counts['labels',len(labels)]+=1
            counts['pair_gap',varying,len(labels)]+=1
            print(json.dumps([i,[format(v,'x') for v in f],[f.index(v) for v in cover],
                             varying,list(labels)],separators=(',',':')),file=out)
    for k,n in sorted(counts.items()):print(*k,n)
if __name__=='__main__':main()
