"""Follow-up to #316. Feed the public initial observation of #314 through the released solver."""
import subprocess
from inputs import case
from compile_tables import compile_program
from compose import evaluate
from formula import *
sys.path.insert(0,'../third_handoff')
from commands import advance,follow,run


def main():
    public=json.load(open('six.json'))
    c=case(['six',0,73],public['initial'])
    print(c)
    raw=subprocess.check_output(['target/release/exit-requests','audit'],
                                 input=json.dumps(c)+'\n',text=True)
    with open('target/six','w') as f:f.write(raw)
    _,calls,n,rows=json.loads(raw)
    t=Tree(c,rows)
    print('calls',calls,'paths',n,'exits',len(t.ids),'failures',certify(t)[:5])
    r=public['r']
    columns=public['columns']
    groups=defaultdict(set)
    for j,path in enumerate(t.hist):
        u=t.root
        for a in path:
            u=u.actions[a]
            if u.h==2:break
        assert u.h==2
        groups[u.routes[0]].add(t.labels[j])
    def hits(e,x):return (t.pay[e][0]>>(10*r+x))&1
    mask={i:sum(1<<x for x in range(10) if any(hits(e,x) for e in exits))
          for i,exits in groups.items()}
    pos={m for m in mask.values() if m}
    maximal=sorted(m for m in pos if not any(m!=k and m&k==m for k in pos))
    print('S prefixes',len(groups),'positive',sum(bool(m) for m in mask.values()),'maximal',maximal)
    assert maximal==public['maximal']
    for x in columns:
        print('column',x,'offers',sum(hits(e,x) for e in t.ids),
              'prefixes',sum((m>>x)&1 for m in mask.values()))
    print('shared across prefixes',sum(1 for e in t.ids if sum(e in a for a in groups.values())>1))
    assert n==len(t.ids) and not certify(t)
    p=compile_program(t,-1)
    idx=hole_pairs(t)
    want=np.zeros((len(t.ids),1,81),dtype=np.int64)
    for x in columns:
        for e in t.ids:want[e,0,idx.index(10*r+x)]=hits(e,x)
    slim=np.zeros_like(want)
    for x in columns:
        ids=[j for j,m in mask.items() if all(m>>y&1 for y in columns if y!=x)]
        a=ids[0]
        pick={y:min(e for e in groups[a] if hits(e,y)) for y in columns if y!=x}
        print('omit',x,'prefix',a,'choices',len(ids),'representatives',pick)
        for y,e in pick.items():slim[e,0,idx.index(10*r+y)]=1
    for X in [want,slim]:
        vals=[]
        for b in range(64):
            V=X.copy()
            for j,x in enumerate(columns):
                if not b>>j&1:V[0:,0,idx.index(10*r+x)]=0
            vals.append(evaluate(p,V))
            assert vals[-1]==min(5,b.bit_count())
        print('offers',int(X.sum()),'63 nonempty tests',Counter(vals[1:]))
    print('slim counts',[int(slim[:,:,idx.index(10*r+x)].sum()) for x in columns])
    def best(cols,name):
        domain=sum(1<<y for y in cols)
        maximal={m&domain for m in pos}
        maximal=sorted(m for m in maximal if not any(m!=z and m&z==m for z in maximal))
        used=set()
        allowed=np.zeros_like(want)
        masked=np.zeros_like(want)
        for x in cols:
            for e in t.ids:allowed[e,0,idx.index(10*r+x)]=hits(e,x)
        for goal in maximal:
            options=[]
            for a,m in mask.items():
                if m&domain!=goal:continue
                dp={0:()}
                for e in sorted(groups[a]):
                    z=sum(1<<x for x in cols if hits(e,x))
                    for bits,ls in list(dp.items()):
                        if bits|z not in dp or len(dp[bits|z])>len(ls)+1:
                            dp[bits|z]=ls+(e,)
                options.append((len(dp[goal]),a,dp[goal]))
            cnt,a,es=min(options)
            print(name,goal,'options',len(options),'prefix',a,'fewest',cnt,'exits',es)
            assert not used.intersection(es)
            used.update(es)
            for x in cols:
                if goal>>x&1:
                    e=next(e for e in es if hits(e,x))
                    masked[e,0,idx.index(10*r+x)]=1
        print(name,'offers',int(allowed.sum()),'min offers',int(masked.sum()),'min exits',len(used))
        dp={0:()}
        options=0
        union=0
        for e in sorted(t.ids):
            z=sum(1<<x for x in cols if hits(e,x))
            if not z:continue
            options+=1
            union|=z
            for bits,ls in list(dp.items()):
                if bits|z not in dp or len(dp[bits|z])>len(ls)+1:
                    dp[bits|z]=ls+(e,)
        print(name,'positive exits',options,'reachable S',union.bit_count(),'oracle cover',dp[union])
        print(name,'chosen exits and all supported S',
              [(e,''.join(str(x) for x in cols if hits(e,x))) for e in sorted(used)])
        for b in range(1<<len(cols)):
            q=sum(1<<x for j,x in enumerate(cols) if b>>j&1)
            bound=max((q&goal).bit_count() for goal in maximal)
            test=masked.copy()
            for x in cols:
                if not q>>x&1:test[:,0,idx.index(10*r+x)]=0
            assert evaluate(p,test)==bound
        print(name,'passed subset count',1<<len(cols))
        if name=='all':
            items=[]
            shared={}
            for e,j,k in zip(*np.nonzero(masked)):
                xy=f'{idx[k]:02}'
                path=t.hist[t.ids[e][0]]
                seq=c[3][1:]
                state=c[3][0],3,tuple(c[2]),0,c[1]+xy
                keys=[]
                u=t.root
                for a in path:
                    p0,d,v,g,h=a
                    key,state=advance(seq,state,p0,d,v)
                    keys.append(key)
                    if u.h<2:
                        u=u.actions[a]
                        if u.h==2:
                            assert shared.setdefault(u.routes[0],keys.copy())==keys
                assert key and state[-1]==xy
                for pat in (['DD'] if len(path)==4 else ['DD','DPD','PDD']):
                    suffix=follow(seq,state,pat)
                    if suffix:break
                assert suffix
                keys+=suffix
                assert max(map(len,keys))<=40
                holes=c[1]+xy+''.join(str((int(xy[-1])+x)%10) for x in range(1,96))
                items.append(dict(tag=f'{e}.{xy}',keys=keys,pieces=seq+c[4]+'IJLOSTZ'*2,
                                  start=[c[2]+[0]*8,3,0,c[3][0]],garbage=holes))
            traces=run(items)
            with open('target/six_keys','w') as out:
                for a in items:
                    path=traces[a['tag']]
                    e=int(a['tag'].split('.')[0])
                    for k,(p0,d,b,G,h) in enumerate(t.hist[t.ids[e][0]]):
                        assert path[k][6]==p0 and path[k+1][1:4]==[G,list(b)+[0]*(15-len(b)),h]
                    assert path[-1][0]==5 and len(path)<=7
                    print(json.dumps(a,separators=(',',':')),file=out)
            print('verified keys',len(items),'locks',sum(len(q['keys']) for q in items))
    best(columns,'six')
    best([x for x in range(10) if x!=r],'all')
if __name__=='__main__':main()
