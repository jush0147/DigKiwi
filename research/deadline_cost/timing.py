"""Exploratory core CPU time only. No per-hour extrapolation."""
from atlas import *

def measure(build,src,dst):
    rows=[]
    for i,o,d,c in positions(src):
        p=quick(o,c,build)
        pair=packet(o,7,choices=[c['wide'],c['move']])
        r,=parse10(compute(build,[pair]))
        w,g=scores(r,c['wide']),scores(r,c['move'])
        assert p['wide']['stop'] or p['wide']['covered']==w[1]
        assert p['single']['covered']<=g[0]
        assert not p['use'] or g[0]>w[1]
        rows.append(dict(i=i,worlds=r.count,full_us=r.cpu,bounded_us=p['wide']['cpu']+p['single']['cpu'],
            full=int(g[0]>w[1]),bounded=p['use'],stop_w=p['wide']['stop'],stop_s=p['single']['stop']))
    table(dst/'cpu.csv',rows)
    for tag in ('full','bounded'):
        v=[r[tag+'_us'] for r in rows]
        print(tag,sum(r[tag] for r in rows),np.percentile(v,[50,95,99,100]),sum(t>250000 for t in v),sum(v))
if __name__=='__main__':measure(*map(Path,sys.argv[1:]))
