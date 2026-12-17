"""Run one sequential job and account for the whole child process tree."""
import json,resource,subprocess,sys,time
from pathlib import Path
log=Path(__file__).with_name('cpu.jsonl')
used=sum(json.loads(x)['cpu_s'] for x in log.read_text().splitlines()) if log.exists() else 0
assert used<1200
start=time.monotonic()
r=subprocess.run(sys.argv[2:])
u=resource.getrusage(resource.RUSAGE_CHILDREN)
row=dict(job=sys.argv[1],status=r.returncode,cpu_s=u.ru_utime+u.ru_stime,wall_s=time.monotonic()-start,max_child_kib=u.ru_maxrss)
with log.open('a') as f:print(json.dumps(row),file=f)
print(row,file=sys.stderr)
sys.exit(r.returncode)
