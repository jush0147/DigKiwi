"""The policy accepts only observations and Wide's recommendations."""
from follow7 import *
from single import feature

def prefer(o,w,a):
    h=(1023^o['rows'][o['garbage_rows']-1-a.dig]).bit_length()-1
    return (a.p!=w.p,feature(a.cap,h),a.token)

def action(o,w,a):
    (steps,g,held),=check([(o,'',[a.token])])
    s,=steps
    assert s['piece']==a.p and s['digs']==a.dig and g==a.g
    return dict(move=a.token,wide=w.token,keys=s['keys'],changed=int(not a.wide))

def first(tape,build,full=False):
    flags=['full'] if full else []
    a=list(anchors(tape,solve(build,list(visits(tape)),flags)))
    raw=solve(build,[job for _,job in stages(tape,a)],flags)
    # Min over time, then earliest expiring target. Any later record
    # cannot change the choice. Also recomputed on truncated input.
    for (t,j),(o,d,n,k),acts,w in sorted(records(tape,a,raw),key=lambda r:(sum(r[0]),r[0][0])):
        if w.possible or o['remaining']<20 or o['garbage_rows']<5:continue
        m=request(o,d)[5]
        opts=[a for a in acts if a.joint==m]
        if not opts:continue
        alt=min(opts,key=lambda a:prefer(o,w,a))
        assert o['locked']==t+j and not alt.wide
        return dict(t=t+j,origin=t,need=n,limit=k,mask=m,before=w.lo,
                    options=len(opts),**action(o,w,alt))

def guard(choice,root,o,d,build,full=False):
    done=root['remaining']-o['remaining']
    age=o['locked']-root['locked']
    n=choice['need']-done
    k=choice['limit']-age
    if n<=0:n=k=0
    assert 0<=n<=k and 1<=age<=6 and 0<=done<5 and d['action']=='play'
    job=(*request(o,d,n,k),5-done,2-age+done)
    flags=['guard']+(['full'] if full else [])
    raw=subprocess.check_output([build/'action',*flags],text=True,input=encode([*rules(),job]))
    group,empty=raw.split('@\n')
    assert not empty
    acts=list(parse(group))
    w,=[a for a in acts if a.wide]
    if w.lo:return dict(move=w.token,wide=w.token,keys=d['inputs'],changed=0)
    alt=min((a for a in acts if a.lo),key=lambda a:prefer(o,w,a))
    return action(o,w,alt)
