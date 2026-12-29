"""Regenerate only those Wide tables with a robust return, using the public module."""
from summarize_return import src,HERE,read,N
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip,subprocess,json,sys
def check(host):
    def replay(i):
        a,_=read(src/f'{i:02}.json.gz')
        rows=[json.loads(v)for v in gzip.open(src/f'{i:02}.jsonl.gz')]
        indices=[t for t,f in enumerate(a)if f and f['offers']]
        if not indices:return 0
        payload=''.join(json.dumps([rows[t]['observation'],rows[t]['decision']])+'\n'for t in indices)
        data=subprocess.check_output(['node',HERE/'policy.mjs',host],input=payload,text=True)
        assert [json.loads(v)[0]for v in data.splitlines()]==[a[t]for t in indices]
        return len(indices)
    with ThreadPoolExecutor(4)as workers:
        count=sum(workers.map(replay,range(N)))
    print('re-generated public reply and recovery tables',count)
if __name__=='__main__':check(Path(sys.argv[1]).resolve())
