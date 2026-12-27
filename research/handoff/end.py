from find import *
def initial():
    for i,(z,g,L,k) in enumerate(cases()):
        if z['left']!=z['r'] or z['r']>=4:continue
        for s in range(L[k-1][1],z['id'][2]):
            a=info(g[s]['observation'])
            if a['left']>4:continue
            assert len(a['holes'])==a['left']
            yield i,s,z,g,dict(a,b=a['b']+[0]*6,cross=a['left']-z['r'])

def classify(x,profile):
    full=[len(v)-x['left'] if v else 3 for _,v,_ in profile]
    old=next((i for i,(t,_,_) in enumerate(profile) if t),3)
    for j,(t,v,_) in enumerate(profile):
        assert not t or len(t)==x['cross']+j
        assert not v or (t and len(v)>=x['left']+j)
    opt=min(full)
    return old,full,opt,old<3 and opt<3 and full[old]>opt

def collect():
    starts=list(initial())
    print(len(starts),'starts')
    raw=call(['finish'],[z[-1] for z in starts])
    n=collections.Counter()
    with open('target/end','w') as out:
        for (i,s,z,g,x),p in zip(starts,raw,strict=True):
            t,f,v,diff=classify(x,p)
            n[t,v,diff]+=1
            if diff:print(i,z['id'],s,x['cross'],t,f)
            dump(out,[i,s,x,p])
    print(sorted(n.items()))
if __name__=='__main__':collect()
