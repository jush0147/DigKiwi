"""Verify reported choices, locks and estimates without counting starts twice."""
import json,sys,subprocess,gzip,csv,math
from pathlib import Path
from collections import Counter,defaultdict
from tempfile import TemporaryDirectory
import runpy
mod=runpy.run_path(str(Path(__file__).resolve().with_name("panel.py")))
HERE,N,src,read,dump=(mod[k]for k in ("HERE","N","src","read","dump"))
import numpy as np
from shifted import audit
from second import Replay

def summarize(vector,ids):
    x=np.array(vector)
    return dict(mean=float(x.mean()),ci95=np.quantile(x[ids].mean(axis=1),[.025,.975]).tolist())
def wilson(n,k):
    z=1.959963984540054
    p=k/n
    v=1+z*z/n
    a=(p+z*z/(2*n))/v
    b=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/v
    return dict(hits=k,n=n,rate=p,ci95=[a-b,a+b])
def timings(v):
    return dict(n=len(v),p50_p95_p99_max=np.quantile(v,[.5,.95,.99,1]).tolist(),over250=sum(x>250 for x in v))
def distribution(v):
    out=Counter(v)
    return dict(mean=sum(v)/len(v),median=float(np.median(v)),best=min(v),failures=out[241],
                hits={k:sum(x<=k for x in v)for k in [175,170,165,159,156]},histogram=dict(sorted(out.items())))
def writecsv(dst,rows):
    with dst.open('w')as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
def cases(data):
    n=0
    for case in data:
        o=case['o']
        for z in case['selected']:
            for p in z['paths']:
                hold=o['hold']
                state=Replay(o)
                for cur,st in zip([o['current'],o['next'][0]],p['steps'],strict=True):
                    hold=state.play(cur,hold,st)
                    n+=1
                assert z['endpoint']=='/'.join(map(str,[o['remaining']-state.remaining,state.g,hold,*st['cap']]))
    return n

def main(dst,mode):
    dst.mkdir(parents=True,exist_ok=True)
    tree=subprocess.check_output([sys.executable,HERE/'tilings.py'])
    (dst/'tilings.json').write_bytes(tree)
    data=subprocess.check_output(['node',HERE/'examples.mjs'])
    (dst/'examples.json').write_bytes(data)
    result=json.loads(subprocess.check_output(['node',HERE/'audit.mjs',src,mode]))
    ev=result['records']
    verify=result['report']
    verify['example_locks']=cases(json.loads(data))
    assert verify['games']==N
    by=defaultdict(list)
    for r in ev:by[r['i']].append(r)
    times=defaultdict(list)
    games=[]
    with TemporaryDirectory() as tmp:
        for i in range(N):
            name=f'{i:02}'
            *rows,end=map(json.loads,gzip.open(src/(name+'.jsonl.gz')))
            events,arm=read(src/(name+'.json.gz'))
            clock=read(src/(name+'.clock.gz'))
            status=end['status']
            orig=dict(status=status,pieces=end['pieces'],remaining=100-end['cleared'],
                        trace=[[v['observation'],v['decision']['inputs']]for v in rows])
            assert arm['pieces']==orig['pieces'] and arm['remaining']==orig['remaining']
            # shifted.audit expects the active type after Hold in that slot.
            # Actual empty Hold and preview shifts are checked in audit.mjs.
            shadow=json.loads(json.dumps([orig,{**arm,'status':status}]))
            for g in shadow:
                for o,k in g['trace']:
                    if k[0]=='Hold'and o['hold']is None:o['hold']=o['next'][0]
            dump(Path(tmp)/(name+'.json.gz'),[[0,shadow]])
            local=by[i]
            a=Counter()
            for r in local:
                for tag in ['one','retrospective','offers']:
                    a[tag]+=int(r[tag]>0)
                for tag in ['possible','actual','gain','loss','strict','unknown','different','taken','saved','uniform']:
                    a[tag]+=r[tag]
                a['varied']+=int(r['width']>1)
                a['two_clean']+=int(r['cleanWidth']>1)
                a['varied_robust']+=int(r['width']>1 and r['offers']>0)
            t=0
            for obs,e,c in zip(rows,events,clock,strict=True):
                assert bool(e)==bool(c)
                if not e:continue
                x,y,z=c
                us=obs['wall_us']/1000
                times['query'].append(x)
                times['geometry'].append(y)
                times['diagnostic'].append(z)
                times['extra'].append(x+y)
                times['sum_with_wide'].append(us+x+y)
                t+=x+y
            times['panel_extra_per_start'].append(t)
            times['wide'].extend(o['wall_us']/1000 for o in rows)
            def inputs(g):return sum(len(k)for _,k in g['trace'])
            assert inputs(orig)-inputs(arm)==a['saved']
            games.append(dict(i=i,seed=end['seed'],status=status,wide=orig['pieces'] if status=='finish'else 241,
                              back=arm['pieces'] if status=='finish'else 241,keys=inputs(orig),return_keys=inputs(arm),
                              windows=len(local),**a))
        verify.update(audit(src,Path(tmp)))
    assert verify['second_locks']==verify['wide']+verify['back']
    ids=np.random.default_rng(359156).integers(N,size=(10000,N))
    def col(k):return [r[k]for r in games]
    stats={}
    for k in list(games[0])[5:]:
        x=col(k)
        stats[k]=dict(total=sum(x),positive=sum(z>0 for z in x),**summarize(x,ids))
    repeated=[r for r in ev if r['offers']]
    out=dict(primary=wilson(N,stats['actual']['positive']),audit=verify,
             wide=distribution(col('wide')),back=distribution(col('back')),zero_upper=1-.05**(1/N),
             starts=stats,window_counts=dict(variants=sum(r['offers']for r in repeated),
             max_alternatives=max(r['offers']for r in repeated),
             different_fraction=sum(r['uniform']for r in repeated)/len(repeated),
             width=sorted(Counter((r['width'],r['cleanWidth'],int(bool(r['offers'])))for r in ev).items())),
             milliseconds={k:timings(v)for k,v in times.items()})
    writecsv(dst/'games.csv',games)
    writecsv(dst/'windows.csv',ev)
    (dst/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(verify,out['primary'])
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2]if len(sys.argv)>2 else 'check')
