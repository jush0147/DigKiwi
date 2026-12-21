"""Rebuild the deterministic audit from the pinned branch, no online play."""
import json
import lzma
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import time

os.chdir(Path(__file__).parent)
assert __debug__
os.environ.pop('PYTHONOPTIMIZE', None)
os.environ['PYTHONDONTWRITEBYTECODE']='1'
Path('target').mkdir(exist_ok=True)
tmp = Path(tempfile.mkdtemp(prefix='verify.',dir='target'))
out=tmp/'data'
out.mkdir()
print(f'Output {out}',flush=True)


def cpu():
    s=resource.getrusage(resource.RUSAGE_CHILDREN)
    return s.ru_utime+s.ru_stime


def run(*args,src=None,dst=None):
    t,c=time.monotonic(),cpu()
    with open(src or os.devnull,'rb') as inp,open(dst or os.devnull,'wb') as sink:
        subprocess.run(args,stdin=inp,stdout=sink if dst else None,check=True)
    print(args[0],f'{cpu()-c:.3f} CPU s, {time.monotonic()-t:.3f} wall s', flush=True)


run('python3','../three_digs/shapes.py',tmp/'shapes')
run('python3','extract.py',tmp)
for name in ('bridge','search'):
    run('g++','-O3','-std=c++17','-Wall','-Wextra',name+'.cpp','-o',tmp/name)
run('cargo','build','--release','--locked','--bin','verify')
cargo=json.loads(subprocess.check_output(['cargo','metadata','--no-deps','--locked','--format-version=1']))
verify=Path(cargo['target_directory'])/'release'/'verify'
run(verify,tmp,'lift')
run(tmp/'bridge',tmp/'shapes',src=tmp/'cases',dst=tmp/'bridges')
(out/'bridges.txt').write_bytes((tmp/'bridges').read_bytes())
for mode in ('public','extended'):
    run(tmp/'search',tmp/'shapes','5',src=tmp/mode,dst=tmp/(mode+'.paths'))
    run(verify,tmp,mode,dst=out/'coupled.txt' if mode=='public' else None)
    for suffix in ('','.paths'):
        file=mode+suffix
        with lzma.open(out/(file+'.xz'),'wb',preset=4) as f:
            f.write((tmp/file).read_bytes())
run('python3','summarize.py',tmp)
if Path('data').exists():
    assert sorted(p.name for p in out.iterdir())==sorted(p.name for p in Path('data').iterdir())
    for f in out.iterdir():
        read=lzma.open if f.suffix=='.xz' else open
        with read(f,'rb') as a,read(Path('data')/f.name,'rb') as b:
            assert a.read()==b.read(),f.name
    print('All decoded artifacts match.')
