"""Exploratory geometry audit of the matched-shape contrast."""
from measure import *

def metrics(o):
    g=o['garbage_rows']
    rows=o['rows'][g:]
    roof=empty=0
    for r in reversed(rows):
        roof|=r
        empty+=(roof^r).bit_count()
    return empty,sum(r.bit_count() for r in rows)

def trace(src,dst):
    plans=json.loads((HERE/'design/plans.json').read_bytes())
    results=[]; stats=[]
    for j,d in enumerate(plans):
        if d['arm'][1]==d['arm'][2]:continue
        paths=trajectories(src,j)
        for w,cell in enumerate(paths):
            press,shape=[cell[idx] for idx in d['arm'][1:3]]
            n=d['u']-d['t']
            assert press['trace'][n][0]!=shape['trace'][n][0]
            joined=None
            for k in range(n,min(len(shape['trace']),len(press['trace']))):
                x,y=(q['trace'][k][0] for q in (shape,press))
                if x==y and joined is None:
                    joined=k-n
                    assert shape['trace'][k:]==press['trace'][k:] and shape['remaining']==press['remaining']
                hx,ax=metrics(x)
                hy,ay=metrics(y)
                delta=y['remaining']-x['remaining']
                assert (ax-ay+delta)%10==0
                results.append(dict(case=j,cell=w,i=d['i'],ix=d['ix'],later=k-n,
                                    delta=delta,area=ax-ay,buried=hx-hy,joined=int(joined is not None)))
                if k==n:
                    initial=hy-hx
                    assert initial>=0 and delta==ax-ay==0
            stats.append(dict(case=j,i=d['i'],ix=d['ix'],cell=w,saved=initial,join=joined,
                              diff=digs(shape,24-d['t'])-digs(press,24-d['t'])))
    table(dst/'shape_cells.csv',stats)
    summary=[]
    for k in range(12):
        group=[r for r in results if r['later']==k]
        summary.append(dict(later=k,n=len(group),**{name:sum(a[name] for a in group)
                            for name in ('delta','area','buried','joined')}))
    table(dst/'shape_progress.csv',summary)
    details={}
    for name,pick in [('tie',lambda r:r==0),('one',lambda r:r==1),('two_plus',lambda r:r>=2),
                      ('strict',lambda r:r>0),('all',lambda r:True)]:
        bycase=defaultdict(list)
        ids={}
        for r in stats:
            if pick(r['saved']):
                bycase[r['case']].append(r['diff'])
                ids[r['case']]=r['i']
        details[name]=estimate(list(ids.values()),[np.mean(v) for v in bycase.values()])
    (dst/'shape_groups.json').write_text(json.dumps(details,indent=2)+'\n')
    print('geometry',details)
if __name__=='__main__':trace(*map(Path,sys.argv[1:]))
