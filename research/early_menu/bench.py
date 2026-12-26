"""Solve all fixed roots, alternating order on two separate passes. Do not run two workers."""
from pathlib import Path
import time,json,resource,subprocess,sys,lzma
def measure(mode,name):
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    t=time.perf_counter()
    with open('target/roots','rb') as f,open(name,'wb') as out:
        subprocess.run(['target/release/early-menu',mode],stdin=f,stdout=out,check=True)
    elapsed=time.perf_counter()-t
    end=resource.getrusage(resource.RUSAGE_CHILDREN)
    print(name,'wall',round(elapsed,4),'user',round(end.ru_utime-before.ru_utime,4),'system',round(end.ru_stime-before.ru_stime,4),flush=True)
def compare(name,second):
    a=open(name)
    b=open(second)
    for i,(x,y) in enumerate(zip(a,b,strict=True)):
        assert json.loads(x)[1:]==json.loads(y)[1:],i
    assert i==1841
if __name__=='__main__':
    for k,mode in [(1,'full'),(1,'prune'),(2,'prune'),(2,'full')]:
        name=f'target/{mode}.{k}'
        measure(mode,name)
        if k==2:compare(f'target/{mode}.1',name)
