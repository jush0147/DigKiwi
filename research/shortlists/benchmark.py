"""Single-process interleaved timings. No game simulation or key planning."""
from boards import *
import numpy as np
def bench(b,s,d):
    jobs=list(inputs(s,64))
    expected=list(csv.DictReader((d/'atlas.csv').open()))
    def times(tasks,n):
        return subprocess.check_output([b/'cover','bench',str(n)],text=True,
                                        input=encode([*rules(),*(x[-1] for x in tasks)])).splitlines()
    # Include a warm-up block within the timed process but discard its results.
    warm=48
    data=times(jobs[:warm]+jobs,3)[9*warm:]
    assert len(data)==9*len(expected)==9*len(jobs)
    rows=[]
    for j,(i,t,z) in enumerate(jobs):
        for line in data[9*j:9*(j+1)]:
            k,r,ns,select,mask,nodes=map(int,line.split())
            tag=['direct','two_new','refine'][r]
            assert nodes==int(expected[j][tag+'_nodes'])
            assert mask.bit_count()==int(expected[j][tag])
            assert int(bool(select))==int(expected[j][tag+'_hit'])
            rows.append([i,t,k,r,ns])
    dump(d/'clock.csv.gz',('i,t,repeat,mode,ns\n'+''.join(','.join(map(str,z))+'\n' for z in rows)).encode())
    for r in range(3):
        x=np.asarray([v[-1] for v in rows if v[3]==r])/1e6
        print(r,len(x),x.mean(),np.quantile(x,[.5,.95,.99,1]))
if __name__=='__main__':bench(*map(Path,sys.argv[1:]))
