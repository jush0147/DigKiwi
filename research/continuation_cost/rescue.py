"""After the primary test. Separate loss at the exit from continuation loss."""
from rank import R,Path,sys,job,encode,rules,cap,check,table,subprocess,json
from collections import Counter
import gzip,csv

def run(b,d,late):
    stem="after_four" if late else "rescue"
    s=R.HERE/'blind'
    events=R.read(s/'events.gz')
    out=[];jobs=[];meta=[]
    for i,row in enumerate(csv.DictReader((s/'per_start.csv').open())):
        if int(row['best10'])>=0:continue
        (t,arms),=R.read(s/'forks'/f'{i:02}.json.gz')
        baseline=json.loads(gzip.decompress((s/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[t+10])['observation']
        for j,(state,arm) in enumerate(zip(events[i]['states'],arms,strict=True)):
            k=max(4 if late else 0,state[0]);r=10-k
            o=arm['trace'][k][0]
            need=o['remaining']-baseline['remaining']
            assert 1<=need and arm['trace'][10][0]['remaining']>baseline['remaining']
            z=dict(i=i,t=t,exit=j,length=k,need=need,locks=r,grade='-',moves='')
            out.append(z)
            if r>6 or need>o['garbage_rows']:continue
            assert 0<=r-need<=5
            jobs.append((*job(o),*[int(a>=r)*need for a in range(7)]))
            meta.append((z,o))
    print('queries',len(jobs),'of',len(out),flush=True)
    lines=subprocess.check_output([b/'rescue'],text=True,input=encode([*rules(),*jobs])).splitlines()
    todo=[];refs=[]
    for line,(z,o)in zip(lines,meta,strict=True):
        g,*moves=line.split()
        z.update(grade=g,moves=' '.join(moves))
        if g=='2':
            todo.append((o,'',moves))
            refs.append(z)
    keys=[]
    for z,(steps,g,h)in zip(refs,check(todo),strict=True):
        assert len(steps)<=z['locks'] and sum(v['digs'] for v in steps)==z['need']
        keys.append([z['i'],z['exit'],[v['keys'] for v in steps]])
    status=Counter()
    for i in sorted({z['i'] for z in out}):
        group={z['grade']for z in out if z['i']==i}
        status['possible'if '2'in group else 'impossible'if group=={'0'}else 'unknown']+=1
    print(status,Counter(v['grade']for v in out))
    table(d/(stem+'.csv'),out)
    R.write(d/(stem+'.gz'),keys)
if __name__=='__main__':
    for late in (False,True):run(*map(Path,sys.argv[1:]),late)
