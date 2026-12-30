"""Post hoc execution of the same decision over every eligible observation."""
from summarize_return import HERE,src,N,read,timings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess,sys,json,gzip
def run(i):
    return json.loads(subprocess.check_output(['node',HERE/'guard.mjs',src,f'{i:02}',sys.argv[2]]))
def calculate(raw):
    full=calls=0
    cost=[];times=[];total=[]
    for i in range(N):
        slots,_=read(src/f'{i:02}.json.gz')
        data=json.loads((raw/f'{i:02}.json').read_bytes())
        baseline=list(map(json.loads,gzip.open(src/f'{i:02}.jsonl.gz')))
        assert [v['t']for v in data]==[t for t,v in enumerate(slots)if v]
        for r in data:
            f=slots[r['t']]
            n=len(f['pool'])
            assert r['calls']==(n if f['one']else 1)
            full+=n
            calls+=r['calls']
            times.append(r['ms'])
            cost.append(r['ms']+baseline[r['t']]['wall_us']/1000)
        total.append(sum(r['ms']for r in data))
    print(json.dumps(dict(original=full,calls=calls,ms=timings(times),sum_with_archived_wide=timings(cost),
                          per_start=timings(total)),indent=2))
if __name__=='__main__':
    folder=Path(sys.argv[1])
    if len(sys.argv)>2:
        folder.mkdir()
        with ThreadPoolExecutor(4)as p:
            for i,data in enumerate(p.map(run,range(N))):
                (folder/f'{i:02}.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    calculate(folder)
