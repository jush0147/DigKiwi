"""Extract every direct score pair. A zero claim requires no extra action."""
from concurrent.futures import ThreadPoolExecutor
import gzip,subprocess,sys
from pathlib import Path
from data import forms,encode,panel,packet
from analyze import read

def write(binary,folder):
    claims=read(folder/'direct.txt')
    inputs=[]
    for k,o in panel().items():
        v=claims[k]
        inputs.append((*k,*packet(o),len(v.points),*(x for p in v.points for x in p)))
    def job(j):
        return subprocess.check_output([binary],input=encode([*forms(),*inputs[j::4]]),text=True)
    with ThreadPoolExecutor(4) as pool: result=''.join(pool.map(job,range(4)))
    assert len(result.splitlines())==24*sum(len(v.points) for v in claims.values())
    (folder/'trees.txt.gz').write_bytes(gzip.compress(result.encode(),mtime=0))

if __name__=='__main__':write(sys.argv[1],Path(sys.argv[2]))
