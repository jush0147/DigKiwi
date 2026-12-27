"""From public history and the current proposal to an exhaustive menu."""
from rank import R,Path,sys,due,job,encode,rules,cap,check,table,subprocess
from boards import PIECES
import json

def public(history,recommendation):
    o=history[-1];t=o['locked']
    if t<6 or not o['hold'] or o['remaining']<15:return
    assert t+1==len(history)
    want=[0]*6
    for r in range(1,7):
        j=t+r-6
        if j<6:continue
        a=history[j]
        if a['remaining']<20 or a['garbage_rows']<4 or not a['hold'] or not history[j-2]['hold']:continue
        n=4-a['remaining']+o['remaining']
        if 0<n<=r:
            assert n<=o['garbage_rows'] and r-n<=2
            want[r-1]=n
    if not any(want):return
    x=recommendation
    return (*job(o),PIECES.index(x['piece']),x['rotation'],x['column'],x['row']-o['garbage_rows'],*want)

def solve(b,cmd,rows):
    return subprocess.check_output([b/cmd[0],*cmd[1:]],text=True,input=encode([*rules(),*rows])).splitlines()

def inspect(b,rows,all_events=False):
    ask=[];prefix=[];times=[]
    for r in rows:
        prefix.append(r['observation'])
        if r['decision']['action']!='play':break
        req=public(prefix,r['decision'])
        if req:times.append(len(prefix)-1);ask.append(req)
    active={}
    for t,line in zip(times,solve(b,['watch'],ask),strict=True):
        if line=='-':continue
        code,*path=line.split()
        active[t]=(list(map(int,code)),path)
    jobs=[(*job(prefix[t]),*v) for t,(v,p) in active.items()]
    for t,line in zip(active,solve(b,['menu','16'],jobs),strict=True):
        stat,*items=line.split(' | ')
        leaves,n,m=map(int,stat.split())
        lim,path=active[t]
        if all_events:
            yield t,lim,path,n,m
        elif 2<=n==m<=16:
            assert len(items)==n
            o=prefix[t];states=[];paths=[]
            for item in items:
                code,steps=item.split(' / ')
                k,g,h,*c=code.split()
                states.append([int(k),int(g),h,list(map(int,c))])
                paths.append(steps.split())
            weights=json.loads((R.HERE/'data/weights.json').read_bytes())['weights']
            ranked,=solve(b,['exit'],[weights,(*job(o),*lim)])
            assert int(ranked.split()[0])==leaves
            cert=[];ids=[]
            for steps,g,h in check([(o,'',p) for p in paths+[path,ranked.split()[2:]]]):
                key=[len(steps),g,h,list(steps[-1]['cap'])]
                assert all(sum(s['digs'] for s in steps[:j])>=k for j,k in enumerate(lim))
                ids.append(states.index(key))
                cert.append([s['keys']for s in steps])
            assert ids[:-2]==list(range(n))
            yield dict(t=t,due=lim,states=states,moves=paths,plans=cert[:-2],first=ids[-2],rank=ids[-1])
            return

def event(b,rows):
    trigger=next(inspect(b,rows),None)
    if trigger:
        assert next(inspect(b,rows[:trigger['t']+1]))==trigger
    return trigger

def regression(b):
    import csv
    counts={(int(r['i']),int(r['t'])):(int(r['lower']),int(r['upper'])) for r in csv.DictReader((R.HERE/'data/counts.csv').open())}
    prior={(int(r['i']),int(r['t'])):r for r in csv.DictReader((R.HERE/'data/rank.csv').open())}
    events=R.roots()
    for i in range(64):
        rows=R.tape(i)
        v=list(inspect(b,rows,True))
        assert {t for t,*_ in v}==set(events[i]),i
        for t,lim,path,n,m in v:
            old=events[i][t][0]
            assert lim==due(old) and path==old['moves'].split() and counts[i,t]==(n,m)
            assert (i,t) in prior
    print('Public input agrees with all 1153 historical events.')
if __name__=='__main__':regression(Path(sys.argv[1]))
