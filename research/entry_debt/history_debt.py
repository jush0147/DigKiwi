"""Development only. Historical gates and Wide's later target are read by the analyst."""
from release import *
from collections import Counter

SRC=PREV/'blind'

def old_classes():
    def marks(name):
        groups={}
        for r in csv.DictReader((PREV/'extra'/f'{name}.csv').open()):
            groups.setdefault(int(r['i']),set()).add(r['grade'])
        return groups
    initial,late=marks('rescue'),marks('after_four')
    for i,v in enumerate(R.read(SRC/'events.gz')):
        if i not in initial:continue
        label='no' if initial[i]=={'0'} else 'yes' if '2' in initial[i] else 'later' if '2' in late[i] else 'open'
        a=tape(SRC,i);t=v['t']
        o=a[t]['observation']
        target=o['remaining']-a[t+10]['observation']['remaining']
        (t2,arms),=R.read(SRC/'forks'/f'{i:02}.json.gz')
        assert t==t2
        yield i,v,o,target,arms,label

def packets():
    for i,v,o,y,arms,label in old_classes():
        if label not in ['no','yes']:continue
        h,q,_,g,*_=job(o)
        mask=sum(1<<PIECES.index(p)for p in pool(o))
        m=v['due'][-1]
        assert y<=len(h)+1
        extras=[''] if y<=len(h) else [str(x)for x in range(10)if str(x)!=h[-1]]
        for z in extras:
            for j,(k,ng,hold,cap)in enumerate(v['states']):
                req=(y-m,(h+z)[m:y],q,hold,mask,k,ng,len(cap),*cap)
                at=arms[j]['trace'][k][0]
                assert k>=4 and ng==at['garbage_rows'] and job(at)[0][:min(g,y)-m]==h[m:y]
                word=''.join(arms[j]['trace'][s][0]['next'][-1]for s in range(1,5))
                yield (i,j,z,label,y,word,job(at)[0][:y-m]==req[1]),o,v,req

def chunks(b,d):
    d.mkdir(exist_ok=True,parents=True)
    jobs=[q for _,_,_,q in packets()]
    def one(item):
        exe,flag,a,c=item
        cmd=[b/exe]+([str(flag)]if flag else [])
        raw=subprocess.check_output(cmd,input=encode([*rules(),*jobs[a:c]]),text=True)
        (d/f'{exe}{flag}_{a}').write_text(raw)
    tasks=[('suffixes',0,j,j+2)for j in range(0,len(jobs),2)]
    tasks.extend(('project',k,0,len(jobs))for k in (1,2,3))
    with ThreadPoolExecutor(3)as ex:
        list(ex.map(one,tasks))
    print('all suffix jobs finished',len(jobs))

def delayed(b,d):
    d.mkdir(exist_ok=True,parents=True)
    args=[]
    for i,v,o,y,arms,label in old_classes():
        if label!='open':continue
        for j,(a,(k,g,held,cap))in enumerate(zip(arms,v['states'],strict=True)):
            now=a['trace'][k][0]
            h,q,hold,g,*cap=job(now)
            r=10-k
            extra=''.join(a['trace'][k+t][0]['next'][-1]for t in range(1,r-5))
            need=y-v['due'][-1]
            assert need<=g and len(q+extra)==r and r<=9 and r-need<=6
            req=(h[:need],q+extra,hold,g,*cap,*[int(t>=r)*need for t in range(10)])
            args.append((i,j,now,extra,need,req))
    def visit(arg):
        i,j,now,extra,need,req=arg
        line=subprocess.check_output([b/'nine'],text=True,input=encode([*rules(),req]))
        g,*moves=line.split()
        if moves:
            (steps,_,_),=check([(now,extra,moves)])
            assert sum(r['digs']for r in steps)==need
        print('old',i,j,g,flush=True)
        return dict(i=i,exit=j,extra=extra,need=need,grade=g,moves=moves,keys=[r['keys']for r in steps]if moves else [])
    with ThreadPoolExecutor(2)as ex:
        result=list(ex.map(visit,args))
    R.write(d/'delayed.gz',result)
if __name__=='__main__':
    mode,b,d=sys.argv[1:]
    dict(chunks=chunks,delayed=delayed)[mode](Path(b),Path(d))
