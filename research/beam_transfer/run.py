"""Frozen 100L study. Run in this directory. Never samples new trials."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import lzma,resource,subprocess,sys,time

N=420
ARMS='CLPRJTU'
def cpu():
    x=resource.getrusage(resource.RUSAGE_CHILDREN)
    return x.ru_utime+x.ru_stime

def run(dev):
    assert __debug__
    Path('target').mkdir(exist_ok=True)
    subprocess.run(['python3','../three_digs/shapes.py','target/shapes'],check=True)
    subprocess.run(['python3','control.py'],check=True)
    subprocess.run(['cargo','build','--release','--locked','--target-dir','target'],check=True)
    seeds=list(range(1,13)) if dev else list(map(int,Path('seeds.txt').read_text().split()))
    assert len(set(seeds))==len(seeds)==(12 if dev else N)
    def play(i):
        b=i*len(seeds)//4
        e=(i+1)*len(seeds)//4
        records=''.join(f'{j} {seeds[j]}\n' for j in range(b,e))
        # Shards are ordered. Each includes an integer number of rotations in the trial.
        with open('target/run'+str(i),'wb') as f:
            subprocess.run(['target/release/roll'],input=records.encode(),stdout=f,
                            check=True,timeout=900)
    c,t=cpu(),time.monotonic()
    with ThreadPoolExecutor(4) as ex:list(ex.map(play,range(4)))
    print(f'roll {cpu()-c:.3f} CPU s {time.monotonic()-t:.3f} wall s',flush=True)
    name='pilot' if dev else 'trial'
    raw=b''.join(Path('target/run'+str(i)).read_bytes() for i in range(4))
    assert [int(l.split()[1]) for l in raw.splitlines() if l.startswith(b'S ')]==seeds
    out=Path('target',name+'.xz')
    out.write_bytes(lzma.compress(raw,preset=3))
    if not dev and Path('trial.xz').exists():
        def records(log):
            for line in log.splitlines():
                yield line.rsplit(b' ',2)[0] if line.startswith(b'A ') else line
        from itertools import zip_longest
        assert all(a==b for a,b in zip_longest(records(raw),records(lzma.open('trial.xz').read())))
        print('All records match except timing, which is not compared.')
    subprocess.run(['python3','score.py',str(out),'target/'+name],check=True)

if __name__=='__main__':run('--dev' in sys.argv)
