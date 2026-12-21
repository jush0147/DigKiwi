"""Post-trial test. Physically remove out-of-goal holes and replay truncated choices."""
from check import h
from pathlib import Path
import concurrent.futures, lzma, subprocess

assert __debug__
Path('target').mkdir(exist_ok=True)
subprocess.run(['python3','../three_digs/shapes.py','target/shapes'],check=True)
subprocess.run(['g++','-O3','-std=c++17','-march=x86-64-v3','-fsanitize=undefined',
                '-fno-sanitize-recover=all','mask.cpp','-o','target/mask'],check=True)
p=[Path(f'target/short{i}') for i in range(4)]
out=[x.open('w') for x in p]
total=reused=0
for l in lzma.open('trial.xz','rt'):
    if l.startswith('S '):
        _,seed,pieces,holes=l.split()
        states=[]
        seen=set()
    elif l.startswith('D '):
        _,ix,d,g,hold,a,b,n,acts,hits,*work=l.split()
        states.append((int(d),int(g),int(a),hold,b,acts,hits,work))
    else:
        _,arm,_,_,*indices=l.split()
        for i in map(int,indices):
            d,g,a,hold,b,acts,hits,work=states[i]
            j=h(arm,d,g)
            if j==g:continue
            if (i,j) in seen:
                reused+=1
                continue
            seen.add((i,j))
            print(b,hold,pieces[a:a+6],holes[d:d+j],int(acts[2*j-2:2*j])-1,hits[j-1],
                  work[j-1],file=out[total%4])
            total+=1
for f in out:f.close()
print(total,'truncated choices and',reused,'reuses',flush=True)

def run(file):
    with file.open() as f:
        return subprocess.check_output(['target/mask'],stdin=f,text=True).strip()

with concurrent.futures.ThreadPoolExecutor(4) as ex:
    checks=list(ex.map(run,p))
print(*checks,sep='\n')
assert sum(int(x.split()[0]) for x in checks)==total
