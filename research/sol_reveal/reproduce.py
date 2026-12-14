"""Regenerate the frozen source streams and compare with the archive, without editing it."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import resource
import subprocess
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DATA=HERE/'data'
BINARY=ROOT/'target/release/examples/sol_reveal'


def call(*args):
    raw=subprocess.check_output([BINARY,*map(str,args)],cwd=ROOT)
    return list(map(json.loads,raw.splitlines()))


def main():
    assert __debug__
    assert hashlib.sha256((ROOT/'models/spatial_bc4.txt').read_bytes()).hexdigest() == (
        'd99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412')
    for name,start,n,cap in [('pilot',13912001001,4,0),('natural',13912002001,16,0),
                            ('engineering',13912003001,1000,2),('stress',13912100001,20000,12)]:
        if cap:
            rows=call('stress',start,n,cap)
            assert rows==list(map(json.loads,gzip.open(DATA/(name+'.jsonl.gz'))))
        else:
            with ThreadPoolExecutor(3) as pool:
                rows=list(pool.map(lambda i:call(i,'probe')[0],range(start,start+n)))
            assert rows==json.load(gzip.open(DATA/(name+'.json.gz')))
        for row in rows:
            if 'inc' in row:
                args=['case',row['seed']] if cap else [row['seed']]
                assert call(*args)==[json.load(gzip.open(DATA/(name+'_table.json.gz')))]
        print(name,len(rows),'OK',flush=True)
    subprocess.run(['python3',HERE/'check_table.py'],check=True)


if __name__=='__main__':
    start=time.monotonic()
    main()
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    print('cpu',r.ru_utime+r.ru_stime+time.process_time(),'wall',time.monotonic()-start,
          'peak child KiB',r.ru_maxrss)
