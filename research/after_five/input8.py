from pathlib import Path
import sys,json,gzip,csv,subprocess
from collections import Counter,defaultdict
from itertools import permutations
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'frontier5'
sys.path.insert(0,str(OLD))
from states import query,rules,encode,dump,table,PIECES,check

from order5 import frontier

def words(o):
    assert o['hold']
    src=o['current']+''.join(o['next'])
    # All residual letters can be inferred: six sources fit between
    # the previous boundary and the current preview, or cross one.
    known=(o['locked']+1+len(src))%7
    seq=src[-known:] if known else ''
    assert len(set(seq))==known
    pool=[p for p in PIECES if p not in seq]
    if len(pool)==1:return [pool[0]+p for p in PIECES]
    return [a+b for a,b in permutations(pool,2)]

def cases():
    access={int(a['i']):a for a in csv.DictReader((OLD/'forced/access.csv').open()) if a['arm']=='3'}
    for a in csv.DictReader((OLD/'blind/follow.csv').open()):
        i=int(a['i'])
        tape=json.loads(gzip.decompress((OLD/f'forced/{i:02}.json.gz').read_bytes()))[0][1][1]['trace'][1:]
        o=tape[0][0]
        # Only baseline public information and scheduled bits define a
        # fresh plan. Held constant prefixes come from the actual tape.
        choice=json.loads(gzip.decompress((OLD/f'blind/{i:02}.json.gz').read_bytes()))[0]
        assert choice['after'][0]==choice['after'][1]
        pattern=max(frontier(choice['after'][0]),key=lambda z:(z.bit_count(),z))
        n=pattern.bit_count()
        assert n==int(a['sub_max']) and n>=4
        holes=query(o,n+1)[0]
        src=o['current']+''.join(o['next'])
        pool=words(o)
        for t in range(5):
            assert tape[t][0]['remaining']-tape[t+1][0]['remaining']==pattern>>(4-t)&1
        jobs=[]
        for start,target in ((5,pattern),(3,pattern),(2,pattern),(0,pattern),(0,-1),(0,-2),(0,-3)):
            v=tape[start][0]
            d=o['remaining']-v['remaining']
            h,_,hold,g,z,*cap=query(v,n+1-d)
            assert holes[d:]==h and src[start:]==(v['current']+''.join(v['next']))[:6-start]
            jobs.append((start,target,n,d,holes,src,hold,g,z,*cap,len(pool),*pool))
        yield i,access[i],tape,jobs,pool
if __name__=='__main__':
    d=list(cases())
    print(len(d),Counter(len(z[-1]) for z in d))
    p=Path(sys.argv[1])
    (p/'input').write_text(encode([*rules(),*(r for x in d for r in x[3])]))
