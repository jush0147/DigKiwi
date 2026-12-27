"""Prospective paired experiment. Baseline, audit, public solver, closed-loop fork."""
from measure9 import *
import entry_starts as base
from hashlib import sha256

def hashes(b):
    return {k:sha256((b/k).read_bytes()).hexdigest() for k in
            ['digkiwi-play','watch','menu','exit','hold_open','fast','nine-host']}

# Reuse all nested overlap checks and add the most recent prospective panel.
old=base.disjoint
def disjoint(seeds,freeze):
    old(seeds,freeze)
    assert set(seeds).isdisjoint(json.loads((E/'blind/draw.json').read_bytes())['seeds'])

base.hashes=hashes
base.disjoint=disjoint

def summary(rows,d):
    assert len(rows)==64
    ids=np.random.default_rng(90924).integers(64,size=(10000,64))
    def diff(x):
        x=np.array(x)
        return dict(mean=float(x.mean()),ci=np.quantile(x[ids].mean(1),[.025,.975]).tolist(),
                    wins=int((x>0).sum()),losses=int((x<0).sum()))
    r={k:diff([a[k]for a in rows])for k in ['saved','target_delta','sustain','key_delta']+
       ['delta'+str(j)for j in range(1,25)]}
    for key,name in [('wide','w9'),('new','p9')]:
        a=[z[key]for z in rows]
        r[key]=dict(mean=mean(a),best=min(a),hits={str(h):sum(v<=h for v in a)for h in [156,159,165,170,175]},
                    failures=a.count(241),target=sum(z[name]>=6 for z in rows))
    groups={k:[int(z['cpu_us'])for z in csv.DictReader((d/'probes.csv').open())if int(z['k'])==k]for k in range(4)}
    groups['policy']=[int(z['cpu_us'])for z in csv.DictReader((d/'builds.csv').open())]
    r['timings']={}
    for k,v in groups.items():
        r['timings'][k]=dict(n=len(v),quantiles_us=np.quantile(v,[.5,.95,1]).tolist(),
                             within={str(ms):sum(x<=ms*1000 for x in v)for ms in [25,50,100,250]})
    x=np.array(groups[0])/np.maximum(groups[2],1)
    ix=np.random.default_rng(90925).integers(len(x),size=(10000,len(x)))
    r['ratio']=dict(median=float(np.median(x)),ci=np.quantile(np.median(x[ix],axis=1),[.025,.975]).tolist())
    r['answers']=dict(Counter(z['answer'] for z in rows))
    r['activated']=sum(bool(z['used'])for z in rows)
    (d/'report.json').write_text(json.dumps(r,indent=1)+'\n')
    print({k:r[k]for k in ['delta24','delta9','target_delta','saved','ratio','answers','new','wide']})

def main(mode,b,s,d):
    if mode=='draw':
        assert s.resolve()==(HERE/'blind').resolve()
        return base.draw(b,s)
    assert mode in ('play','audit','repeat')
    if mode=='play':
        reg='research/fast_release/blind/draw.json'
        m=json.loads((s/'draw.json').read_bytes())
        assert not base.git('status','--porcelain')and hashes(b)==m['binaries']
        assert base.git('show','HEAD:'+reg)==(s/'draw.json').read_bytes()
        assert not base.git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
        disjoint(m['seeds'],m['freeze'])
        def generate(i):base.generate(b,s,i,m['seeds'][i])
        with ThreadPoolExecutor(4)as ex:
            for i,_ in enumerate(ex.map(generate,range(64)),1):
                if not i%8:print('starts',i,flush=True)
        base.verify(b,s,d,64)
        base.analyze(b,s,d,True)
    else:base.play(b,s,d,mode)
    books=run(b,s,d,d)
    forks(b,s,d,books,mode=='audit')
    summary(scores(s,d),d)

if __name__=='__main__':
    mode=sys.argv[1];b,s=map(Path,sys.argv[2:4])
    main(mode,b,s,s if mode in ('play','draw') else Path(sys.argv[4]))
