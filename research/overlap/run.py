"""Build, run in contiguous shards, validate and optionally reproduce the frozen log."""
import hashlib, lzma, os, resource, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
assert __debug__
Path('target').mkdir(exist_ok=True)
ARMS = [i+j for i in '012F' for j in '012F']+['LL','33','44']
N = 4096
W = 56

def cpu():
    x=resource.getrusage(resource.RUSAGE_CHILDREN)
    return x.ru_utime+x.ru_stime

def run(dev):
    subprocess.run(['python3','../three_digs/shapes.py','target/shapes'],check=True)
    subprocess.run(['cargo','build','--locked','--release','--bin','roll','--target-dir','target'],check=True)
    seeds=list(range(1,33)) if dev else list(map(int,Path('seeds.txt').read_text().split()))
    assert len(set(seeds))==len(seeds)==(32 if dev else N)
    base='target/dev' if dev else 'target/trial'
    def play(i):
        env=dict(os.environ)
        if dev: env['AUDIT']='1'
        else: env.pop('AUDIT',None)
        with open(base+str(i),'wb') as f:
            subprocess.run(['target/release/roll',str(W),','.join(ARMS)],
                input=''.join(f'{k}\n' for k in seeds[i*len(seeds)//4:(i+1)*len(seeds)//4]).encode(),
                stdout=f,check=True,env=env,timeout=1200)
    c,t=cpu(),time.monotonic()
    with ThreadPoolExecutor(4) as ex: list(ex.map(play,range(4)))
    print(f'roll {cpu()-c:.3f} CPU s {time.monotonic()-t:.3f} wall s',flush=True)
    log=b''.join(Path(base+str(i)).read_bytes() for i in range(4))
    assert [int(l.split()[1]) for l in log.splitlines() if l.startswith(b'S ')]==seeds
    print(len(log),hashlib.sha256(log).hexdigest(),flush=True)
    Path(base+'.log').write_bytes(log)
    if not dev:
        if Path('trial.xz').exists():
            assert lzma.open('trial.xz').read()==log
            print('All uncompressed decisions match.')
        else:
            Path('target/trial.xz').write_bytes(lzma.compress(log,preset=3))
    subprocess.run(['python3','check.py',base+'.log',base+'.csv'],check=True)
    subprocess.run(['python3','stats.py',base+'.csv',base+'.json'],check=True)
    if not dev:
        for product in ('trial.csv','trial.json'):
            if Path(product).exists():
                assert Path('target',product).read_bytes()==Path(product).read_bytes()
                print(product,'matches.')

if __name__=='__main__':
    run('--dev' in sys.argv)
