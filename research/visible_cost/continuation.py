"""Exploratory audit of where the forecast goes after the single changed lock."""
from measure import HERE,N,s,load,left,arrival,event,terms,U,summarize,table
from pathlib import Path
from collections import Counter
import json,sys,subprocess

def check(i,b):
    _,wide,sub,log,_,first=load(s,i)
    t=first['t']
    v=first['v']
    goal=left(wide,t)-first['count']
    z=arrival(sub,goal)
    assert z<=240
    trace=sub['trace'][t:z]
    keys=[r[1]for r in trace]
    plans=json.loads(subprocess.check_output(['node',HERE/'continuation.mjs'],input=json.dumps(trace),text=True))
    inputs=[dict(o=o,count=o['remaining']-goal,players=[p])for (o,k),p in zip(trace,plans,strict=True)]
    output=[json.loads(r)['v']for r in subprocess.check_output(['node',HERE/'actions.mjs',b/'price'],
             input=json.dumps(inputs),text=True).splitlines()]
    root=output[0]
    assert root['costs']==v['costs'] and root['indices'][0]==v['best']
    assert root['root']==v['root'] and keys[0]==v['keys']
    diff=Counter()
    for r in log:
        if r['t']>t:diff.update(event(r))
    for j,w in enumerate(output):
        x=sub['trace'][t+j+1][0]['next'][-1]
        after=output[j+1]['root'] if j+1<len(output) else 0
        assert w['costs'][w['indices'][0]][2+w['pool'].index(x)]==1+after
        if j:
            # Only the played action is labeled on this arm.
            d=inputs[j]["count"]
            diff.subtract(event(dict(v=w,x=x,count=d)))
    k=v['pool'].index(first['x'])+2
    pred=v['costs'][v['indices'][0]][k]-v['costs'][v['best']][k]
    saved=arrival(wide,goal)-z
    assert sum(diff[k]for k in terms)==U*(saved-pred)
    w,p=[v['costs'][k][0]for k in [v['indices'][0],v['best']]]
    return dict(i=i,t=t,wide=w,sub=p,forecast=pred,saved=saved,
                **{k:diff[k]/U for k in terms},same_piece=int(w[0]==p[0]),
                digs=int(p.endswith('/-1'))-int(w.endswith('/-1')))

def main(b,dst):
    result=[]
    for i in range(N):
        if load(s,i)[-1]:result.append(check(i,b))
    table(dst/'continuation.csv',result)
    out=summarize(result,terms)
    out['digs']=dict(Counter(r['digs'] for r in result))
    out['same_piece']=sum(r['same_piece'] for r in result)
    (dst/'continuation.json').write_text(json.dumps(out,indent=2)+'\n')
    print('continuations',len(result),out['digs'])

if __name__=='__main__':main(*map(Path,sys.argv[1:]))
