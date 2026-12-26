from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'delay'))
from choice7 import (ROOT,PIECES,query,request,solve,parse_joint,check,dump,table,tapes,rules,encode,
                     Counter,defaultdict,gzip,json,csv,subprocess,ThreadPoolExecutor)
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
SRC=ROOT/'delay/blind'

@lru_cache(None)
def suffix(pool,n=4):
    if not n:return ['']
    return [p+s for p in pool for s in suffix(pool.replace(p,'') or PIECES,n-1)]

def pool(o):
    src=o['current']+''.join(o['next'])
    n=o['locked']%7
    return ''.join(p for p in PIECES if not n or p not in src[-n:])

def packet(o,goal,n=0,k=0,mid=0,choices=None):
    h,_,held,g,num,*cap=query(o,goal)
    seq=o['current']+''.join(o['next'])
    m=sum(1<<PIECES.index(v) for v in pool(o))
    a='*' if choices is None else ':'+':'.join(sorted(set(choices)))+':'
    return (n,k,mid,goal,h,seq,held,m,g,num,*cap,a)

def jobs(o,c,goal):
    for n,k,mid in ((0,0,0),(0,0,5),(c['need'],c['limit'],5)):
        yield packet(o,goal,n,k,mid)

def old():
    for i,tape in tapes(SRC):
        data=json.loads(gzip.decompress((SRC/f'{i:02}.json.gz').read_bytes()))
        if not data:continue
        c=data['first']
        row=tape[c['t']]
        yield i,row['observation'],row['decision'],c

@dataclass
class Reply:
    count:int
    nodes:int
    cpu:int
    actions:dict
    paths:dict

def parse10(raw):
    acts={};paths=defaultdict(dict)
    for line in raw.splitlines():
        a,*bits=line.split()
        if a=='@':
            yield Reply(*map(int,bits),acts,dict(paths))
            acts={};paths=defaultdict(dict)
        elif a=='W':
            p,b,*moves=bits
            assert p not in paths[b]
            paths[b][p]=[b,*moves]
        else:
            assert a not in acts
            acts[a]=[int(z,2) for z in bits]
    assert not acts and not paths

def compute(build,tasks,flags=()):
    return subprocess.check_output([build/'ten',*flags],input=encode([*rules(),*tasks]),text=True)

def scores(r,a):
    return [x.bit_count() for x in r.actions.get(a,[0]*4)]

def study(build,folder,goal):
    folder.mkdir(parents=True,exist_ok=True)
    def one(z):
        i,o,d,c=z
        raw=compute(build,list(jobs(o,c,goal)))
        dump(folder/f'{i:02}.gz',raw.encode())
        rows=list(parse10(raw))
        assert len(rows)==3
        return [i,rows[0].count,*(x.cpu for x in rows),*(max([scores(x,a)[0] for a in x.actions]+[0]) for x in rows),
                scores(rows[0],c['wide'])[0],scores(rows[0],c['move'])[0],scores(rows[2],c['move'])[0]]
    data=[z for z in old() if z[1]['garbage_rows']>=goal]
    with ThreadPoolExecutor(4) as p:
        for line in p.map(one,data):print(*line,flush=True)

if __name__=='__main__':study(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))

def quick(o,c,build):
    w,g=c['wide'],c['move']
    tasks=[]
    for prefix,tok in (('U',w),('L',g)):
        *job,sel=packet(o,7,choices=[tok])
        tasks.append((*job,prefix+sel))
    raw=compute(build,tasks)
    lines=raw.splitlines()
    results=[]
    assert len(lines)==4
    for tok,line,info in zip((w,g),lines[::2],lines[1::2]):
        a,n,stop,work=line.split()
        _,count,nodes,cpu=info.split()
        assert a==tok
        results.append(dict(covered=int(n),stop=int(stop),work=int(work),nodes=int(nodes),cpu=int(cpu)))
    x,y=results
    return dict(use=int(not x['stop'] and y['covered']>x['covered']),wide=x,single=y)
