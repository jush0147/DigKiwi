"""Public, outcome-free deadline comparisons at the first eligible trigger."""
from public10 import *

NAMES=('free','rolling','old','both')
def positions(src):
    for i,tape in tapes(src):
        data=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        if not data:continue
        c=data['first']
        row=tape[c['t']]
        o,d=row['observation'],row['decision']
        if o['garbage_rows']<7:continue
        yield i,o,d,c

def settings(o,c):
    return [packet(o,7,*( (c['need'],c['limit']) if j&2 else (0,0)),5 if j&1 else 0) for j in range(4)]

def feasible(a,j,m,upper):
    if j==0:return a.grade>=(1 if upper else 2)
    if j==1:return (a.hi if upper else a.lo)==m
    if j==2:return (a.possible if upper else a.old)==1
    return (a.upper if upper else a.joint)==m

def panel(src,build,dst):
    dst.mkdir(parents=True,exist_ok=True)
    def one(case):
        i,o,d,c=case
        raw=compute(build,settings(o,c))
        rs=list(parse10(raw))
        assert len(rs)==4
        data=solve(build,[(o,d,c['need'],c['limit'])])
        acts={a.token:a for a in parse_joint(data.split('@')[0])}
        w,g=c['wide'],c['move']
        m=request(o,d)[5]
        assert acts[w].wide and acts[g].joint==m and not acts[w].possible
        N=len(suffix(pool(o)))
        assert all(r.count==N for r in rs)
        row=dict(i=i,t=o['locked'],worlds=N,wide=w,sub=g)
        for j,(r,k) in enumerate(zip(rs,NAMES)):
            # An absent landing has zero possible paths.
            assert set(r.actions)<=set(acts)
            for side,label in enumerate(('lo','hi','clair','clair_hi')):
                feasible_roots=[a for a in acts if feasible(acts[a],j,m,side%2)]
                assert g in feasible_roots
                best=max(scores(r,a)[side] for a in feasible_roots)
                row[k+'_'+label]=best
                if label=='lo':
                    row[k+'_tok']=min(a for a in feasible_roots if scores(r,a)[side]==best)
                    row[k+'_joint_only']=max([scores(r,a)[side] for a in r.actions]+[0])
                row[k+'_sub_'+label]=scores(r,g)[side]
                if not j:row['wide_'+label]=scores(r,w)[side]
        for label in ('lo','hi','clair','clair_hi'):
            for prefix in ('_','_sub_'):
                x,y,u,v=[row[k+prefix+label] for k in NAMES]
                assert x>=max(y,u)>=min(y,u)>=v
        # Store bitsets and exact root eligibility. Keep CPU timing out of
        # reproducibility checks. The bits of one optimal policy can differ
        # between movement bounds even when both counts agree.
        archive=dict(i=i,packet=settings(o,c),flags=data,masks={k:r.actions for k,r in zip(NAMES,rs)})
        return row,archive
    with ThreadPoolExecutor(2) as p:results=list(p.map(one,positions(src)))
    rows,raw=zip(*results)
    dump(dst/'atlas.gz',json.dumps(raw,separators=(',',':')).encode())
    table(dst/'values.csv',rows)
    n=len(rows)
    def study(k):
        return np.array([r[k]/r['worlds'] for r in rows])
    stats=dict(n=n,words=sum(r['worlds'] for r in rows),rates={},loss={})
    for k in ('wide',*NAMES,*(s+'_sub' for s in NAMES)):
        a=study(k+'_lo');b=study(k+'_hi')
        assert (a<=b).all()
        stats['rates'][k]=dict(lo=a.mean(),hi=b.mean(),diff=int(sum(a!=b)),zero=int(sum(b==0)),
            certain=int(sum(a==1)),clair=study(k+'_clair').mean(),clair_hi=study(k+'_clair_hi').mean())
    for left,right in [('free','rolling'),('rolling','both'),('free','old'),('old','both'),('free','both'),
                       ('free','free_sub'),('both','both_sub'),('wide','free_sub'),
                       ('free_sub','rolling_sub'),('rolling_sub','both_sub'),('free_sub','both_sub'),('wide','both_sub')]:
        a=study(left+'_lo')-study(right+'_hi')
        b=study(left+'_hi')-study(right+'_lo')
        stats['loss'][left+'-'+right]=dict(lo=a.mean(),hi=b.mean(),positive=int(sum(a>0)),
                  negative=int(sum(b<0)),full=int(sum(a==1)),tie=int(sum((a==0)&(b==0))))
    out=json.dumps(stats,indent=2)+'\n'
    (dst/'rates.json').write_text(out)
    print(out)
if __name__=='__main__':panel(*map(Path,sys.argv[1:]))
