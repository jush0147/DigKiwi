"""Obtain full terminal-state sets. Use outcomes only after enumeration."""
from rank import R,Path,sys,due,job,encode,rules,cap,check,table,subprocess
import csv

MAX=16
def identity(o,n):
    return [n,o['garbage_rows'],o['hold'],cap(o)]

def menus(b,d):
    jobs=[];meta=[]
    for i,events in enumerate(R.roots()):
        a=R.tape(i)
        for t,(r,p) in events.items():
            o=a[t]['observation']
            jobs.append((*job(o),*due(r)))
            meta.append((i,t,o,r))
    lines=subprocess.check_output([b/'menu',str(MAX)],text=True,input=encode([*rules(),*jobs])).splitlines()
    todo=[];info=[];counts=[];allkeys=[]
    ranks=csv.DictReader((d/'rank.csv').open())
    for line,(i,t,o,r),prev in zip(lines,meta,ranks,strict=True):
        stat,*entries=line.split(' | ')
        leaves,n,m=map(int,stat.split())
        assert leaves==int(prev['leaves']) and i==int(prev['i']) and t==int(prev['t'])
        assert len(entries)==(n if n==m and n<=MAX else 0)
        counts.append(dict(i=i,t=t,lower=n,upper=m,probed=len(entries)))
        for item in entries:
            state,path=item.split(' / ')
            k,g,h,*c=state.split()
            info.append((i,t,r,[int(k),int(g),h,list(map(int,c))]))
            todo.append((o,'',path.split()))
    table(d/'counts.csv',counts)
    print('menus',len(todo),'exits at',sum(bool(r['probed'])for r in counts),'points')
    for offset in range(0,len(todo),160):
        for j,(steps,g,h) in enumerate(check(todo[offset:offset+160]),offset):
            i,t,r,state=info[j]
            assert [len(steps),g,h,list(steps[-1]['cap'])]==state
            assert all(sum(a['digs'] for a in steps[:k])>=n for k,n in enumerate(due(r)))
            allkeys.append([i,t,state,todo[j][-1],[a['keys']for a in steps]])
    assert len(allkeys)==len(todo)
    R.write(d/'menus.gz',allkeys)

def group(d):
    ranked={(i,t):p for i,t,p in R.read(d/'rank.gz')}
    bank={}
    for i,t,state,moves,p in R.read(d/'menus.gz'):
        bank.setdefault((i,t),[]).append((state,p))
    return ranked,bank

def interventions(d):
    ranked,bank=group(d)
    for i,events in enumerate(R.roots()):
        original=dict(R.read(d/'stored'/f'{i:02}.json.gz'))
        alt=dict(R.read(d/'ranked'/f'{i:02}.json.gz'))
        for t,(r,p) in events.items():
            if (i,t) not in bank:continue
            candidates=bank[i,t]
            keys=[str(state) for state,_ in candidates]
            assert len(set(keys))==len(keys)
            def key(arm,q):
                return str(identity(arm['trace'][len(q)][0],len(q)))
            a=original[t][1];b=alt[t][0]
            u,v=key(a,p),key(b,ranked[i,t])
            assert u in keys and v in keys
            if u==v:assert a['trace'][len(p):]==b['trace'][len(p):] and a['remaining']==b['remaining']
            seen={u:a,v:b}
            extra=[q for state,q in candidates if str(state) not in seen]
            yield i,t,seen,candidates,extra
def play(b,d):
    extra={(i,t):q for i,t,seen,cand,q in interventions(d)}
    print('other',sum(map(len,extra.values())))
    R.collect(b,d/'other',lambda i,t,o,r,p:extra.get((i,t),[]))
if __name__=='__main__':
    b,d=map(Path,sys.argv[1:3])
    menus(b,d)
    if 'play'in sys.argv:play(b,d)
