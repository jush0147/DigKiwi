"""Reconstruct the exploratory evidence on public data, from the pinned branch."""
import csv, json, lzma, subprocess
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import windows

def verify_intervals():
    groups=defaultdict(Counter)
    for sources in [windows.archival(),windows.ff()]:
        for a,name,rows in sources:
            k=groups['FF' if a=='FF' else '100L']
            for record,u,v in windows.gather(a,name,rows):
                _,_,t,_,_,j,shared,_,_,_,after=record
                depart=t-1
                while rows[depart][1]!=9:depart-=1
                m=rows[depart][3]
                c=t-depart-j-1
                L,rem=divmod(m+3*j+4*c+4-after,10)
                assert c>=0 and not rem and L>=c and after>=4 and c<=(m+3*j)//6
                k.update(events=1,shared=shared,six=shared>=6,consecutive=j>0,
                         disjoint=j>=9,depart_locks=t-depart,ordinary_only=c,
                         tight=c==(m+3*j)//6)
    return dict(groups)

def diagnose():
    groups=defaultdict(Counter)
    changes=Counter()
    read=Counter()
    for l in open('target/events.txt'):
        seed,t,s,g,h,p,f,o,n,d,r,w,hits,prev,b,y=map(int,l.split())
        assert 3<=g<=8 and 1<=r<=6 and (o==n or r>g)
        changes[''.join('1' if x else '0' for x in (p!=f,f!=o,o!=n,p!=n))]+=1
        read[max(r-g,0)]+=1
        for key in ('all',str(g)):
            groups[key].update(n=1,second=p!=n,reroot=p!=f,extend=f!=o,goal=o!=n,
                dummy=d!=n,read=r>g,anchor_changed=b>=0 and b!=n,anchor=s>0,
                one_changed=y!=n,known_before=g>=6 and h!=7,work=w,hits=hits,prev=prev)
    return dict(events=groups,patterns=changes,new_read=read,intervals=verify_intervals())

def make():
    assert __debug__
    dest=Path('target')
    dest.mkdir(exist_ok=True)
    subprocess.run(['python3','../three_digs/shapes.py','target/shapes'],check=True)
    with open('target/windows.json','w') as f:
        subprocess.run(['python3','windows.py'],stdout=f,check=True)
    subprocess.run(['g++','-std=c++17','-O3','-march=x86-64-v3','-Wall','-Wextra',
                    'events.cpp','-o','target/events'],check=True)
    lines=Path('target/pairs').read_bytes().splitlines(keepends=True)
    def part(i):
        block=lines[i*len(lines)//4:(i+1)*len(lines)//4]
        data=subprocess.check_output(['target/events'],input=b''.join(block))
        assert len(data.splitlines())==len(block)
        return data
    with ThreadPoolExecutor(4) as pool:
        (dest/'events.txt').write_bytes(b''.join(pool.map(part,range(4))))
    pack()
def pack():
    dest=Path('target')
    report=diagnose()
    with open(dest/'events.json','w') as f:json.dump(report,f,indent=2);f.write('\n')
    for name in ('windows.csv','events.txt'):
        (dest/(name+'.xz')).write_bytes(lzma.compress((dest/name).read_bytes()))
    for name in ('windows.json','events.json','windows.csv.xz','events.txt.xz'):
        if not Path(name).exists():continue
        op=lzma.open if name.endswith('xz') else open
        with op(name,'rb') as old,op(dest/name,'rb') as fresh:assert old.read()==fresh.read(),name
        print(name,'matches')

if __name__=='__main__':make()
