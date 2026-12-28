"""Constructive menu with a re-optimized fallback. Only an achievable lower bound."""
from menus import *

def choose(tree,us,m):
    # Select one policy maximizing the weighted sum on m. Return piece-word
    # success counts on every pair, including pairs outside m.
    def key(z):
        return sum(w[j]*z[j] for j in bits(m))
    def take(routes,i):
        return max((a[i] for a in routes.values()),key=lambda z:weight(z&m))
    def branch(sub,uu):
        return max((count_vec([take(r,i) for i in uu]) for r in sub.values()),key=key)
    return max(([sum(q) for q in zip(*(branch(sub,uu) for uu in us))] for sub in tree.values()),key=key)

def main():
    tbl=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(open('target/values.csv'))]
    array=list(roots())
    summary=defaultdict(list)
    with open('target/budget','w') as out:
        for i,z,cover,_,_ in map(json.loads,open('target/menus')):
            m,words,us,tr=data(*array[i][1:],'spare')
            opt,f=envelope(tr,us,m)
            assert set(f)=={int(v,16) for v in z}
            prior=tbl[i]['spare_fixed']
            goal=tbl[i]['spare_live']
            left=m
            path=[]
            for k in range(1,len(cover)+1):
                if k==len(cover):
                    now=goal
                    # Replace with the stored optimal partition at this threshold.
                else:
                    cur=choose(tr,us,left)
                    loss=[w[j]*(opt[j]-cur[j]) for j in range(100)]
                    now=goal-sum(loss[j] for j in bits(left))
                    assert min(loss)>=0 and prior<=now<goal,(i,k,min(loss),prior,now,goal,cur,opt)
                    assert k!=1 or prior==now
                    assert now==sum(w[j]*opt[j] for j in bits(m^left))+value(tr,us,left)
                    gain,v=max((sum(loss[j] for j in bits(a&left)),a&left) for a in f)
                    assert gain*len(cover)>=goal-now
                    path.append(f'{v:x}')
                    left&=~v
                assert now>=prior
                prior=now
                if k in (1,2,4,8):summary[k].append((i,now))
            for k in (2,4,8):
                if k>len(cover):summary[k].append((i,goal))
            print(i,*path,file=out)
    def total(field):return sum(Fraction(r[field],r['den']) for r in tbl)
    fixed=total('spare_fixed')
    live=total('spare_live')
    print('exact live mean',float(live/len(tbl)))
    for k,items in sorted(summary.items()):
        assert len(items)==341
        tot=sum(Fraction(v,tbl[i]['den']) for i,v in items)
        print('labels',k,'full',sum(v==tbl[i]['spare_live'] for i,v in items),
              'mean',float(tot/len(tbl)),'fraction of gain',float((tot-fixed)/(live-fixed)))
    print('old-information difference with spare vs without')
    delta=Counter()
    for r in tbl:
        p=r['spare_live']-r['spare_fixed']
        z=r['zero_live']-r['zero_fixed']
        delta[(z>0,p>0,(p>z)-(p<z))]+=1
    print(sorted(delta.items()))
    print('g n zero late spare benefit y_benefit')
    for g in [3,4,5]:
        t=[r for r in tbl if r['g']==g]
        print(g,len(t),*[sum(r[k]>0 for r in t) for k in ('zero_live','late_live','spare_live')],
              *[sum(r['spare_live']>r[k] for r in t)for k in ('spare_fixed','spare_x')])
if __name__=='__main__':main()
