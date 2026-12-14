import resource,sys,time,subprocess,json
from pathlib import Path
path=Path('data/usage.jsonl')
prev=sum(json.loads(l)['cpu'] for l in path.read_text().splitlines()) if path.exists() else 0
assert prev<158
t=time.monotonic()
r=subprocess.run(['prlimit','--as=1073741824','--cpu=19:20','--',sys.executable,*sys.argv[1:]])
u=resource.getrusage(resource.RUSAGE_CHILDREN)
row=dict(job=sys.argv[1:],cpu=u.ru_utime+u.ru_stime,wall=time.monotonic()-t,rss_kib=u.ru_maxrss,rc=r.returncode)
with path.open('a') as f:
    print(json.dumps(row),file=f)
print(row,file=sys.stderr)
sys.exit(r.returncode)
