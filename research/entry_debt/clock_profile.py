"""Separate process CPU measurements. Time only the C++ query including policy output."""
from release import *
def run(b,d):
    src=DIR/'blind'
    events=R.read(src/'events.gz')
    rows=[];times=[]
    for r in csv.DictReader((src/'release.csv').open()):
        if not int(r['used']):continue
        i=int(r['i']);v=events[i];a=tape(src,i)[v['t']]
        rows.append(packet(a['observation'],v['due'],a['decision']))
        times.append(r)
    raw=subprocess.check_output([b/'hold_open','proof'],input=encode([*rules(),*rows]),text=True)
    z=[]
    for r,line in zip(times,(x for x in raw.splitlines()if x.startswith('@')),strict=True):
        n,m,*values,nodes,count,cpu=map(int,line.split()[1:])
        assert nodes==int(r['nodes']) and values==[int(r[k+str(j)]) for k in ['lo','hi']for j in range(8)]
        z.append(dict(i=r['i'],nodes=nodes,cpu_us=cpu))
    table(d/'cpu.csv',z)
    print(np.quantile([v['cpu_us']for v in z],[.5,.95,1]))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
