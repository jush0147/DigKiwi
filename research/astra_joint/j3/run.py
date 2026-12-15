import sys,subprocess,resource,time,gzip,json,hashlib
from pathlib import Path
import concurrent.futures
here=Path(__file__).resolve().parent
sources=[here.parent/f'data/161-{i}-u.gz' for i in range(2)]+[here.parent/'j2/data/u.gz']*2
def entry(i):
    with gzip.open(sources[i]) as f:
        return b''.join(f.readline() for _ in range([53,40,52,71][i]+2))
def run(i):
    exe,folder,phase=sys.argv[1:]
    out=Path(folder)/f'{phase}-{i}.gz'
    assert not out.exists()
    args=[i,[53,40,52,71][i],*(dict(smoke=[0,1],rest=[1,6])[phase])]
    start=time.monotonic()
    p=subprocess.run(['prlimit','--cpu=900:900','--',exe,*map(str,args)],input=entry(i),stdout=subprocess.PIPE)
    t=resource.getrusage(resource.RUSAGE_CHILDREN)
    rec=dict(args=args,cpu=t.ru_stime+t.ru_utime,wall=time.monotonic()-start,kib=t.ru_maxrss,status=p.returncode,sha256=hashlib.sha256(Path(exe).read_bytes()).hexdigest())
    out.write_bytes(gzip.compress(p.stdout,mtime=0))
    out.with_suffix('.json').write_text(json.dumps(rec)+'\n')
    print(rec,flush=True)
    p.check_returncode()
if __name__=='__main__':
    with concurrent.futures.ProcessPoolExecutor(4) as pool:list(pool.map(run,range(4)))
