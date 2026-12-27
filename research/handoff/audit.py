"""Compare computed optima with raw search and with original-engine replays."""
from end import *

def checks():
    raw=list(read('roots')); curves=list(read('curve')); masks=list(read('cubes'))
    assert len(raw)==len(curves)==len(masks)==3000
    n=collections.Counter()
    work=[[0]*3 for _ in range(4)]
    for i,(r,y) in enumerate(zip(curves,read('work'),strict=True)):
        assert r[1:3]==y[1:3] and r[-1][0]==y[-1][0]
        for j,t in enumerate(y[-1]):
            for w in t:
                for k,v in enumerate(w):work[j][k]+=v
    print('full, two, one, raw: [probes, cuts, abstract states]',work)
    for goal in range(5):
        take=[r for x,r in zip(raw,curves) if not goal or x['goal']==goal]
        print('goal',goal,'n',len(take),'scores',[sum(r[1]==a for r in take)for a in range(4)],
              'tight',[sum(f[j]==a for f,a,*_ in take) for j in range(9)])
    print('first depth codes 0 1 2 3 4 5 6 9 full miss',
        [sum(next((j for j,v in enumerate(f) if v==a),9)==k for f,a,*_ in curves)for k in range(10)])
    print('full to physical',sorted(collections.Counter((f[-1],a) for f,a,*_ in curves).items()))
    print('projection nodes',[sum(sum(r[3][j]) for r in curves) for j in range(9)])
    print('k3 below actual height',sum(height(x['b'])>3 for x in raw),
            sum(height(x['b'])>3 and f[3]==a for x,(f,a,*_) in zip(raw,curves)))
    print('games',len({tuple(x['id'][:2])for x in raw}))
    for i,(x,g,L,k) in enumerate(cases()):
        assert raw[i]==x
        path=curves[i][2]
        if not path:continue
        name,num,t=x['id']
        h=prefix(name,num,g,t,str(i),moves=path)
        b=bits(x['b'])
        group=[h]
        for label,j in [('free',1),('bounded',3)]:
            mask=int(masks[i][j],16)
            for vnum,u in enumerate([b&mask,b|(low(9)^mask)]):
                # Include only already public pieces in the planning problem.
                # Unused padding on evaluator side is copied from the full replay.
                group.append(dict(tag=label+str(vnum),keys=path,pieces=h['pieces'][t+1:],
                                  garbage=h['garbage'],start=[unpack(u),len(x['holes']),100-x['left'],x['hold']]))
        runs=run(group)
        base=runs[str(i)]
        assert base[t][2][:9]==x['b'] and base[t][3]==x['hold']
        assert base[t][4]+''.join(base[t][5])==x['tape']
        sig=lambda path:[(r[0],r[1],*r[3:]) for r in path]
        ref=sig(base[t:])
        for key,rows in runs.items():
            s=t if key==str(i) else 0
            assert sig(rows[s:])==ref
            assert max(r[9] for r in rows[s:-1])<=9
            assert rows[-1][0]-rows[s][0]==x['goal']
        n.update(roots=1,prefix=t,continuations=len(path),extra=4)
    print('checked',dict(n))

def finish():
    c=collections.Counter()
    conflicts=set()
    count=set()
    for (i,s,z,g,x),(ii,ss,xx,p) in zip(initial(),read('end'),strict=True):
        assert (i,s,x)==(ii,ss,xx)
        old,full,v,diff=classify(x,p)
        count.add(i)
        if diff:conflicts.add(i)
        c.update(solved=int(v<3),tradeoff=int(diff),late2=int(diff and old==0 and full[1]>v))
        paths=[]
        for j,(to,end,_) in enumerate(p):
            for label,w in [('to',to),('end',end)]:
                if not w:continue
                paths.append(prefix(*z['id'][:2],g,s,str(j)+label,moves=w))
        if not paths:continue
        runs=run(paths)
        for tag,route in runs.items():
            assert route[s][2]==x['b']
            assert route[s][4]+''.join(route[s][5])==x['tape']
            ds=[y[0]-route[s][0] for y in route[s:]]
            assert ds.index(x['cross'])==x['cross']+int(tag[0])
            assert ds[-1]==(x['left'] if tag.endswith('end') else x['cross'])
            c.update(witness=1,prefix=s,tail=len(ds)-1)
    print('end games',len(count),'conflict games',len(conflicts),dict(c))
if __name__=='__main__':
    checks();finish()
