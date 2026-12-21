"""Recompute every F command and work count with unmodified #69."""
import lzma,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
assert __debug__
Path('target').mkdir(exist_ok=True)
subprocess.run(['python3','../three_digs/shapes.py','target/shapes'],check=True)
subprocess.run(['g++','-O3','-std=c++17','-march=x86-64-v3','-Wall','-Wextra',
                'original.cpp','-o','target/original'],check=True)
tasks=[[] for _ in range(4)]
with lzma.open('trial.xz','rt') as f:
    while line:=f.readline():
        _,seed,pieces,holes=line.split()
        for _ in range(6):
            _,arm,num,*_=f.readline().split()
            d=0
            for i in range(int(num)):
                g,h,b,x,back,n,*rest=f.readline().split()
                if arm=='F':
                    a=i+(int(h)!=7)
                    tasks[i%4].append(f'{h} {b} {holes[d:d+int(g)]} {pieces[a:a+6]} {x} {n}\n')
                    d+=int(rest[-1])
def work(group):
    count=int(subprocess.check_output(['target/original'],input=''.join(group).encode()))
    assert len(group)==count
    return count
with ThreadPoolExecutor(4) as ex:
    print('Original controller matches for',sum(ex.map(work,tasks)),'decisions')
