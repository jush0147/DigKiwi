"""Search over all orders of the next bag, never a policy input."""
from diagnose import *
from strip import floor_cost,shape_cost
from concurrent.futures import ThreadPoolExecutor,as_completed

def possible(data,build,actual):
    def task(rec):
        k,lim,h,ends,tape=rec
        for level in (2,1):
            choices=sorted((e for e in ends if e.level>=level and e.t+shape_cost(e.rows,h)<=lim),
                           key=lambda e:e.burden(h))
            if not choices:continue
            # Feed one case at a time. Stop on the first positive.
            with subprocess.Popen([build/'bags'],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as worker:
                worker.stdin.write(encode(rules()))
                for e in choices:
                    worker.stdin.write(encode([(*e.query(level,h,tape[e.t:10] or '-'),lim-10)]))
                    worker.stdin.flush()
                    ok,states,*path=worker.stdout.readline().split()
                    if int(ok):break
                else:path=[]
                worker.stdin.close()
                assert worker.wait()==0
                if path:return k,(level,e,path)
        return k,(0,None,[])
    out={}
    with ThreadPoolExecutor(3) as pool:
        work=[pool.submit(task,q) for q in probes(data) if actual[q[0]][0]!=2]
        for job in as_completed(work):
            k,v=job.result()
            out[k]=v
            print(k,v[0],flush=True)
    return out
