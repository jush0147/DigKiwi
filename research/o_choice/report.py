"""Recreate the draw and replay both arms without using the decision host."""
import csv,gzip,json,math,statistics,sys
from pathlib import Path
import runpy
config=runpy.run_path(str(Path(__file__).with_name('trial.py')))
roots,out,sample,expected,letters=(config[k] for k in ('roots','out','sample','expected','letters'))
from witness import advance

def summ(rows):
    a=[r['F']-r['W'] for r in rows]
    z=dict(pairs=len(rows),delta=statistics.mean(a),wins=sum(x<0 for x in a),
           ties=a.count(0),losses=sum(x>0 for x in a))
    for k in 'WF':
        b=[v[k] for v in rows]
        z[k]=dict(possible=sum(r[k+'can'] for r in rows),hit=sum(r[k+'dig']>=6 for r in rows),
                  digs=statistics.mean(r[k+'dig'] for r in rows),mean=statistics.mean(b),
                  best=min(b),target=sum(x<=159 for x in b),unfinished=b.count(211))
    return z

def read(dest):
    draw=json.load(open(out/'draw.json'))
    assert draw['tapes']==sample(draw['master']) and draw['host']==expected
    rows=[];summary=[];variance=[];locks=0
    for j,root in enumerate(roots):
        subset=[]
        for b in range(0,32,8):
            data=json.load(gzip.open(out/f"{root['game']:02}-{b:02}.json.gz"))
            assert len(data)==16
            for i in range(8):
                tape=draw['tapes'][j][b+i]
                q,h=tape['q'],tape['h']
                one=dict(game=root['game'],t=root['t'],world=b+i,letter=q[6])
                for k,v in zip('FW',data[2*i:2*i+2],strict=True):
                    assert v['arm']==('F0' if k=='F' else 'W') and v['i']==i
                    state=root['o']
                    assert v['trace'][0]==(root['arms'][0]['keys'][0] if k=='F' else root['wideKeys'])
                    start=state['remaining']
                    one[k+'can']=int(bool(root[k] & (1<<letters.index(q[6]))))
                    for s,keys in enumerate(v['trace']):
                        assert state['remaining']>0 and state['locked']<210
                        state=advance(state,keys,q[s:],h[start-state['remaining']:])
                        locks+=1
                        if s==6:one[k+'dig']=start-state['remaining']
                    if len(v['trace'])<7:one[k+'dig']=start-state['remaining']
                    assert state==v['final']
                    assert (v['status']=='finish')==(state['remaining']==0)
                    assert one[k+'dig']<6 or one[k+'can']
                    one[k]=state['locked'] if not state['remaining'] else 211
                rows.append(one)
                subset.append(one)
        diff=[r['F']-r['W'] for r in subset]
        variance.append(statistics.variance(diff)/len(diff))
        summary.append(dict(game=root['game'],**summ(subset)))
    with open(dest/'paired.csv','w')as f:
        writer=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    total=summ(rows)
    se=math.sqrt(sum(variance))/len(roots)
    delta=total['delta']
    print(json.dumps(dict(locks=locks,overall=total,se=se,ci=[delta-1.96*se,delta+1.96*se],roots=summary),indent=2))
if __name__=='__main__':read(Path(sys.argv[1]))
