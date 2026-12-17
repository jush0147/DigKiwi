"""Frozen Astra validation. Use an isolated checked-out Sol checker and Neon executable."""
from pathlib import Path
import hashlib,sys,json,resource,time,subprocess,os
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent))
from layers import trial,ask,bits,s,work,bin,load,exe
assert not any(k.startswith(('NINE_','P1_')) for k in os.environ)
panel=work/'val'
assert hashlib.sha256(panel.read_bytes()).hexdigest()=='9b64aef9907d0e3da4404697617612de8e6648ab938a31bda5e7db2a93765152'
data=list(map(json.loads,panel.read_text().splitlines()))
assert len(data)==24
def obs(i):
    a=data[i-1]; e=a['entry']
    assert a['source_index']==i and a['split']=='val' and a['prefix_replay_verified']
    g=e['g_vis']; n=e['pieces_locked_n']
    assert a['source_seed']==2026121000+i and e['w_true']==161-n-e['r_true']
    assert e['r_true']==g+e['unspawned_garbage'] and e['deadline_row']=='.'*10
    assert (e['r_true']==g)==bool(i%2) and e['hold'] and 4<=g<=6
    o=dict(board_bottom_up=e['board_rows_bottom_up'],hold=e['hold'],current_and_next_five=e['current_and_next_5'],
           bag_mask=e['bag_mask'],revealed=n+7,deadline=' '*10,garbage=g)
    r=bits(o['board_bottom_up'])
    assert r+[0]*(20-len(r))==e['board_rows_u16']
    assert set(s.support(o))==set(e['support_2reveal']) and len(s.support(o))==e['support_2reveal_denom']
    return o
def advance(o,a,c):
    q=o['current_and_next_five']
    r,h=s.lock(o['board_bottom_up'],o['hold'],q[0],a)
    assert o['bag_mask']>>s.BAG.index(c)&1
    m=(o['bag_mask']^(1<<s.BAG.index(c))) or 127
    return dict(board_bottom_up=r,hold=h,current_and_next_five=q[1:]+c,garbage=sum('G' in x for x in r),
                revealed=o['revealed']+1,bag_mask=m,deadline=' '*10)
def cpu():
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time()+u.ru_utime+u.ru_stime
def job(task):
    start=cpu();wall=time.monotonic()
    name,kind,x=task
    if kind=='nine':
        t=trial(x,[])
        t['action']=t['decision']['path'][1:-1].split(', ')
    else:
        p=work/('q'+name)
        p.write_text(json.dumps(x)+'\n')
        r=subprocess.run(['prlimit','--cpu=20:20','--as=805306368:805306368','--',bin,'--eval-jsonl',p,str(p)+'.out','10000'],capture_output=True)
        t=load(Path(str(p)+'.out')) if not r.returncode else dict(status='UNKNOWN',error=r.returncode)
    return dict(key=name,kind=kind,input=x,result=t,cpu=cpu()-start,wall=time.monotonic()-wall,rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
def read(stage):
    path=out/(stage+'.jsonl')
    return {x['key']:x for x in map(json.loads,path.open())} if path.exists() else {}
def run(stage,tasks):
    done=read(stage)
    pending=[t for t in tasks if t[0] not in done]
    spent=sum(x['cpu'] for st in ('first','seven','second','six') for x in read(st).values())
    assert len({x[0] for x in tasks})==len(tasks)
    with (out/(stage+'.jsonl')).open('a') as f, ProcessPoolExecutor(3) as pool:
        for k in range(0,len(pending),3):
            if spent>=1740:raise RuntimeError('budget')
            for x in pool.map(job,pending[k:k+3]):
                print(json.dumps(x,separators=(',',':')),file=f,flush=True)
                spent+=x['cpu']
    records=read(stage)
    print(stage,len(records),round(spent,2),flush=True)
    return {k:v['result'] for k,v in records.items()}
def main():
    first=run('first',[(str(i),'nine',obs(i)) for i in range(1,25)])
    seven=[];second={};six=[]
    for i in range(1,25):
        o=obs(i)
        for w in s.support(o):
            a=advance(o,first[str(i)]['action'],w[0])
            name=f'{i}-{w}'
            seven.append((name,'cert',ask(name,a['board_bottom_up'],a['hold'],a['current_and_next_five']+w[1])))
    fixed=run('seven',seven)
    for name,v in fixed.items():
        if v['status']=='UNSAT':continue
        i,w=name.split('-')
        second[name[:-1]]=advance(obs(int(i)),first[i]['action'],w[0])
    b=run('second',[(k,'nine',v) for k,v in sorted(second.items())])
    for name,v in fixed.items():
        if v['status']=='UNSAT':continue
        a=advance(second[name[:-1]],b[name[:-1]]['action'],name[-1])
        six.append((name,'cert',ask(name,a['board_bottom_up'],a['hold'],a['current_and_next_five'])))
    run('six',six)
if __name__=='__main__': main()
