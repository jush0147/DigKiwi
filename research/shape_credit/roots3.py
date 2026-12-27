from pathlib import Path
import sys
DIR=Path(__file__).resolve().parent
PRE=DIR.parent/'fast_release'
sys.path.insert(0,str(PRE))
from jobs9 import E,PREV,R,tape
from release import encode,rules,job,PIECES,pool,suffix,check,table,np,subprocess,json,gzip,csv
from concurrent.futures import ThreadPoolExecutor

def packet(o):
    h,q,u,g,*c=job(o)
    mask=sum(1<<PIECES.index(p)for p in pool(o))
    return (h,q,u,mask,g,*c)
def windows(s,i):
    for r in tape(s,i):
        o=r['observation']
        if o['locked']>=6 and o['remaining']>=25 and o['garbage_rows']>=7 and o['hold'] and r['decision']['action']=='play':
            yield o
def parse(raw):
    candidates=[]
    for line in raw.splitlines():
        if line.startswith('@'):
            n,c,m,nodes,us=map(int,line.split()[1:])
            assert c==len(candidates)
            yield dict(n=n,candidates=candidates,distinct=m,nodes=nodes,us=us)
            candidates=[]
        elif line.startswith('W'):
            _,word,*path=line.split()
            candidates[-1]['tail'][word]=path
        else:
            a,z=line.split(' / ')
            tag,code,g,h,*c=a.split()
            mask,*moves=z.split()
            assert tag=='A' and len(moves)==6
            candidates.append(dict(code=int(code),g=int(g),h=int(h),cap=list(map(int,c)),mask=int(mask,2),moves=moves,tail={}))
    assert not candidates

def run(b,rows,flags=()):
    data=encode([*rules(),*[packet(o)for o in rows]])
    raw=subprocess.check_output([b/'cycles',*flags],input=data,text=True)
    return list(parse(raw))

def survey(b,s,d,n):
    from collections import Counter
    def one(i):
        rows=list(windows(s,i))
        out=run(b,rows)
        return [(i,o['locked'],r)for o,r in zip(rows,out,strict=True)]
    with ThreadPoolExecutor(4)as ex:
        allrows=[z for group in ex.map(one,range(n))for z in group]
    R.write(d,allrows)
    q=[r['us']for i,t,r in allrows]
    print('us',len(q),sum(q),np.quantile(q,[.5,.95,1]))
    def counts(key):
        def test(r):
            by={}
            for a in r['candidates']:
                by.setdefault(key(a),[]).append(a)
            return any(len({x['mask'].bit_count()for x in v})>1 for v in by.values())
        z=Counter(i for i,t,r in allrows if test(r))
        print(len(z),sum(z.values()))
    print('any',sum(bool(r['candidates'])for i,t,r in allrows))
    for key in (lambda a:0,lambda a:a['code'],lambda a:(a['code'],len(a['cap'])),lambda a:(a['code'],tuple(x.bit_count()for x in a['cap']))):
        counts(key)
if __name__=='__main__':survey(Path(sys.argv[1]),PRE/'blind',Path(sys.argv[2]),int(sys.argv[3]))
