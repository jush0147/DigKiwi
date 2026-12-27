"""Cross-check the examples and keep every trial, including the controls."""
from menus import *
import subprocess

def show(x,m):
    return ' '.join(w for i,w in enumerate(x['words']) if m>>i&1)

def one_lock(x,t,O):
    # All seven candidate pieces tested against each exit in the original engine.
    assert all(t[1][str(e)][:2]==[7,5] for e in O)
    inp=''.join(json.dumps([t[1][str(e)][2],[int(x['holes'][-1])],p])+'\n' for e in O for p in P)
    lines=subprocess.check_output(['target/release/confirm'],text=True,input=inp).splitlines()
    assert len(lines)==len(O)*7
    s=iter(map(json.loads,lines))
    return {e:''.join(p for p in P if any(dig for dig,_ in next(s))) for e in O}

def example(i,x,t):
    B,d,_=extract(x,t)
    F,O=precompute(d)
    print(i,x['holes'],x['tape'],'maximal targets',*[show(x,m) for m in front(F,B)],sep=' | ')
    print('oracle minimum',cover(O,union(O.values())))
    K=set(e for e in O if O[e] in maximal(O.values()))
    def first(a,keep):
        return union(m for (f,b,e),m in d.items() if a==f and e in keep)
    def users(e):
        return sorted({a for a,b,u in d if u==e})
    def groups(m):
        return ''.join(q for q,mask in B.items() if m&mask)
    for a,bs in sorted(F.items()):
        win=first(a,O)
        assert win.bit_count()==evaluate({a:bs},B)
        assert first(a,K).bit_count()==evaluate({a:bs},B,K)
        key=next(p[0] for ((u,b,e),w),p in t[2] if u==a)
        print(a,key,'size',win.bit_count(),'deleted words',show(x,win&~first(a,K)) or '-')
    if i in (116,235):assert all(len(groups(m))==1 for m in O.values())
    if i==235:
        assert not any(set(users(e))&{3445,7691} and 4081 in users(e) for e in O)
        local=one_lock(x,t,O)
        assert set(t[1][str(e)][3] for e in O)=={'O'}
        print('last dig by piece',dict(collections.Counter(local.values())))
        for e in [3452,4342]:
            print(e,'global',show(x,O[e]),'first',users(e),'local',local[e])
    if i==284:
        print('multiple q',[(e,groups(m),users(e)) for e,m in sorted(O.items()) if len(groups(m))>1][:15])
        assert [(e,users(e)) for e,m in O.items() if m.bit_count()==10]==[(5059,[4824])]
        assert all(len(groups(m))==1 for e,m in O.items() if set(users(e))&{5867,9850})

def run_all():
    base=list(read('input'))
    print('distinct source games',len(set(tuple(x['id'][:2]) for x in base)))
    for name in ['input','v']:
        counts=[collections.Counter(),collections.Counter()]
        bad=[[],[]]
        controls=0
        high=edges=links=0
        for i,(x,t) in enumerate(zip(read(name),read(name+'.result'),strict=True)):
            high=max(high,t[0][0])
            edges+=t[0][1]
            links+=t[0][-1]
            if name=='input':
                if i in (116,174):example(i,x,t)
                continue
            if x==dict(base[x['root']],root=x['root']):controls+=1
            if i in (235,284):example(i,x,t)
            row=[]
            for j in [0,1]:
                u=scan(x,t,j)
                row.append(u)
                o,v,one,n,nn,nm,s,m,actions=u
                counts[j].update(roots=1,positive=o>0,oracle_gap=o>v,multi=v>one,strict_loss=s<v)
                if s<v:bad[j].append(i)
            dump(out,row)
        print(name,'peak',high,'edges',edges,'links',links)
        if name=='v':
            print('controls',controls)
            for j in (0,1):print('criterion',j,dict(counts[j]),bad[j])
            assert controls==11 and bad[0]==[235,262,280,284]
if __name__=='__main__':
    with open('target/vsummary','w') as out:run_all()
