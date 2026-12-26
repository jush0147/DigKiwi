"""Archived development counts and timing of ONLY the extra schedule searches."""
from policy5 import *
import numpy as np
from collections import defaultdict

def instrument(build):
    txt=(Path(__file__).parent/'schedule.cpp').read_text()
    src=build/'instrument.cpp'
    txt=txt.replace('        if(fast){','''        struct Timer {
            static long now(){
                timespec ts;
                clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts);
                return ts.tv_sec*1000000000L+ts.tv_nsec;
            }
            long start=now();
            ~Timer(){cerr<<(now()-start)<<"\\n";}
        } timer;
        if(fast){''')
    src.write_text('#include <ctime>\n'+txt)
    subprocess.run(['g++','-std=c++20','-O3','-march=native','-Iresearch/stop_search','-I'+str(build),
                    str(src),'-o',str(build/'instrument')],check=True)

def bench(build,qs,flags):
    raw=subprocess.run([build/'instrument',*flags],input=encode(rules())+(TREE if 'tree' in flags else '')+encode(qs),
                       text=True,capture_output=True,check=True)
    z=list(map(int,raw.stderr.split()))
    v=[tuple(map(int,line.split()[:2])) for line in raw.stdout.splitlines()]
    assert len(qs)==len(z)==len(v)
    return list(zip(v,z))

def summary(z):
    values=np.array(z)/1e6
    return dict(n=len(z),sum_ms=float(values.sum()),mean=float(values.mean()),
                median_p95_p99_max=np.percentile(values,[50,95,99,100]).tolist(),
                over_250=int(np.sum(values>250)))

def devstats(data):
    types=defaultdict(lambda:[0,set(),set()])
    def add(tag,i,t):
        a=types[tag]
        a[0]+=1
        a[1].add((i,t))
        a[2].add(i)
    for game in data:
        for i,t,d,opts in game:
            base,alts=opts[0],opts[1:]
            l,u=base[-2:]
            for m,f,a,b in alts:
                add('matched',i,t)
                if not l or not a:continue
                add('both_three',i,t)
                if le(envelope(u),envelope(a)) and not subset(l,b):
                    add('false',i,t)
                    if envelope(u)==envelope(a):add('false_tie',i,t)
                if subset(u,a) and u!=a:
                    add('inclusion',i,t)
                    if envelope(u)==envelope(a):add('same_box',i,t)
                    if C[envelope(a)][4]>C[envelope(u)][4]:
                        add('fifth',i,t)
                        if f[0]<=base[1][0]:add('eligible',i,t)
    return {k:[n,len(d),len(g)] for k,(n,d,g) in types.items()}

def timing(build,dst):
    instrument(build)
    source=Path(__file__).parent/'dev'
    data=json.loads(gzip.decompress((source/'options.gz').read_bytes()))
    stats=devstats(data)
    first=[]
    for (i,tape),game in zip(tapes(),data,strict=True):
        group=list(menus(tape,build))
        assert len(group)==len(game)
        for (o,d,opts),(k,t,dig,parsed) in zip(group,game,strict=True):
            assert (i,t,d)==(k,o['locked'],dig)
            assert len(opts)==len(parsed)
            blocked=[]
            for (_,m,q,f),(x,e,lo,hi) in zip(opts,parsed,strict=True):
                assert m==x and list(f)==e
                if f[0]<=opts[0][3][0]:blocked.append((q,(lo,hi)))
            if len(blocked)>1:first.append((i,t,blocked))
            if select(parsed):break
    qs=[q for i,t,group in first for q,z in group]
    results=iter(bench(build,qs,['tree','focus']))
    prof=[]
    for i,t,group in first:
        ns=0
        for q,z in group:
            v,a=next(results)
            assert v==z
            ns+=a
        prof.append(dict(i=i,t=t,states=len(group),ns=ns))
    table(dst/'profile.csv',prof)
    out=dict(placements=stats,states=len(qs),menus=summary([a['ns'] for a in prof]))
    print(out,flush=True)
    # Time both solvers including scan path string construction on the original Wide positions.
    p=[q for *_,q in ((i,t,query(o,5)) for i,t,_,o,_ in study() if o['garbage_rows']>=5)]
    timed=[]
    for row,(v,a),(w,b) in zip(csv.DictReader((source/'five.csv').open()),
                        bench(build,p,[]),bench(build,p,['tree']),strict=True):
        assert v==w==(int(row['lo']),int(row['hi']))
        timed.append(dict(i=int(row['i']),t=int(row['index']),scan=a,tree=b))
    table(dst/'solvers.csv',timed)
    for key in ('scan','tree'):out[key]=summary([a[key] for a in timed])
    print(out)
    (dst/'profile.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':timing(*map(Path,sys.argv[1:]))
