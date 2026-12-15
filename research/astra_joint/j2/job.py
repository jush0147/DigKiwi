import json,resource,sys,subprocess,time,hashlib,gzip
from pathlib import Path
root,name,cpu,exe,*args=sys.argv[1:]
dst=Path(root)/name
assert not dst.with_suffix('.json').exists()
h=hashlib.sha256(Path(exe).read_bytes()).hexdigest()
start=time.monotonic()
with dst.with_suffix('.log').open('wb') as out:
    p=subprocess.run(['taskset','-c',cpu,'prlimit','--cpu=1800:1800','--',exe,*args],stdout=out)
t=resource.getrusage(resource.RUSAGE_CHILDREN)
row=dict(name=name,core=cpu,args=args,sha256=h,cpu=t.ru_utime+t.ru_stime,wall=time.monotonic()-start,kib=t.ru_maxrss,status=p.returncode)
dst.with_suffix('.json').write_text(json.dumps(row)+'\n')
print(row,flush=True)
p.check_returncode()
log=dst.with_suffix('.log')
dst.with_suffix('.gz').write_bytes(gzip.compress(log.read_bytes(),mtime=0))
log.unlink()
