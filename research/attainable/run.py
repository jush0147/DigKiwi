"""Compute both inclusion bounds on the whole historical panel."""
from data import encode,forms,panel,packet
from concurrent.futures import ThreadPoolExecutor
import subprocess,sys
from pathlib import Path

def solve(binary,folder):
    inputs=[(*key,*packet(o)) for key,o in panel().items()]
    def one(job):
        mode,part=job
        raw=encode([*forms(),*inputs[part::3]])
        out=subprocess.check_output([binary,mode],text=True,input=raw)
        return out.splitlines()
    with ThreadPoolExecutor(4) as pool:
        tasks={(mode,k):pool.submit(one,(mode,k)) for mode in ('direct','outer') for k in range(3)}
        for mode in ('direct','outer'):
            rows=sum([tasks[mode,k].result() for k in range(3)],[])
            assert len(rows)==len(inputs)
            rows.sort(key=lambda r:tuple(map(int,r.split()[:2])))
            assert [tuple(map(int,x.split()[:2])) for x in rows]==[row[:2] for row in inputs]
            (folder/(mode+'.txt')).write_text('\n'.join(rows)+'\n')
            print(mode,len(rows),flush=True)
if __name__=='__main__':solve(sys.argv[1],Path(sys.argv[2]))
