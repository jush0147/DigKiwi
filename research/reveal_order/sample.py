"""Extract all positive masks for joint hits, reusing the previous action models."""
from concurrent.futures import ThreadPoolExecutor
import gzip,sys,subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'attainable'
sys.path.insert(1,str(PREV))
from data import forms,encode,panel,packet
from analyze import read

def load(folder,mode):
    out={}
    with gzip.open(folder/(mode+'.gz'),'rt') as f:
        for line in f:
            if line.startswith('@'):
                _,i,t=line.split()
                pos=out[int(i),int(t)]={}
            else:
                a,b,c,m=line.split()
                assert (a,b,c) not in pos and int(m)>0
                pos[a,b,c]=int(m)
    return out

def run(binary,folder):
    obs=panel()
    def solve(mode):
        previous=read(PREV/'results'/(mode+'.txt'))
        # A zero clairvoyant mask certifies no joint successes, even after
        # dropping all nonanticipation constraints within the same model.
        inputs=[(*k,*packet(o)) for k,o in obs.items() if previous[k].both]
        def job(part):
            return subprocess.check_output([binary,mode],input=encode([*forms(),*inputs[part::4]]),text=True)
        with ThreadPoolExecutor(4) as pool:rows=''.join(pool.map(job,range(4)))
        (folder/(mode+'.gz')).write_bytes(gzip.compress(rows.encode(),mtime=0))
        table=load(folder,mode)
        assert len(table)==len(inputs)
        for k in previous:
            mask=0
            for v in table.get(k,{}).values(): mask|=v
            assert mask==previous[k].both
        print(mode,len(table),sum(map(len,table.values())),flush=True)
    solve('direct')
    solve('outer')

if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]))
