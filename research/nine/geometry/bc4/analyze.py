"""Recheck decision traces. Usage: analyze.py [live|games] or analyze.py run BIN_DIR."""
import csv,gzip,hashlib,json,os,resource,subprocess,sys,time
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
assert __debug__
def stable(t):
    result={k:v for k,v in t.items() if k not in ('cpu_us','wall_us','geo')}
    result['profile']=dict(t['profile'],stages=[[s,n,c] for s,_,n,c in t['profile']['stages']])
    return result
def table(name,rows):
    with (root/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def games(live):
    rows=[]
    for i in range(2):
        seed=str(int.from_bytes(hashlib.sha256(f'DigKiwi/A3/bc4/v1/{i}'.encode()).digest()[:8],'big'))
        for a in ('base','cache'):
            stem=root/f'{i}-{a}'
            if live and stem.with_suffix('.tmp').exists():
                data=stem.with_suffix('.tmp').read_bytes().splitlines()
                h,*ts=map(json.loads,data[:-1] or data)
            else:
                h,*ts,end=map(json.loads,gzip.open(stem.with_suffix('.gz')))
                job=json.loads(stem.with_suffix('.json').read_text())
                assert (job['seed'],job['arm'],job['i'],job['status'])==(seed,a,i,0)
                assert len(ts)==end['pieces'] and 0<=job['cpu']-end['cpu_us']/1e6<1
                outcome=end['status'],end['pieces'],end['cleared']
                if a=='base': expected=outcome
                elif not live: assert outcome==expected
                stats=Counter()
                for t in ts:
                    for stage,duration,n,c in t['profile']['stages']:
                        stats[stage]+=duration
                        stats['linear']+=c[0]+c[2]
                        stats['mlp']+=c[1]+c[2]
                        stats['spawn']+=c[4]
                    stats.update(t.get('geo',{}))
                def cpu(tail):return sum(t['cpu_us'] for t in ts if t['terminal']==tail)/1e6
                rows.append(dict(i=i,seed=seed,arm=a,status=end['status'],pieces=len(ts),cleared=end['cleared'],
                    cpu=round(job['cpu'],6),wall=round(job['wall'],6),peak_kib=end['image_peak_kib'],
                    continuing=cpu(False),tail=cpu(True),tail_n=sum(t['terminal'] for t in ts),
                    nodes=sum(t['nodes'] for t in ts),pimc=stats['pimc']/1e6,
                    **{k:stats[k] for k in ('linear','mlp','spawn','calls','probes','hits','replaced','large','bypass')}))
            assert h==dict(args=[seed,'100','0','zero','A'],probe=False,reactive=False)
            for j,t in enumerate(ts):
                assert t['turn']==j and t['plan']==t['remaining'] and t['proposal']==t['path']
                assert (t['world_count'],t['world_width'])==(16,36)
            if a=='base':ref=ts
            else:
                for x,y in zip(ref,ts,strict=not live):
                    assert stable(x)==stable(y),(i,x['turn'],[k for k,v in stable(x).items() if stable(y).get(k)!=v])
                m=min(len(ts),len(ref))
                print('source',i,'matched',m,'search seconds',*[round(sum(t['cpu_us'] for t in z[:m])/1e6,2) for z in (ref,ts)])
    if live:return
    table('games.csv',rows)
    for field in ('cpu','wall','continuing','tail','pimc'):
        b,c=[sum(t[field] for t in rows[j::2]) for j in (0,1)]
        print(field,b,c,round(100*(1-c/b),3))
    for b,c in zip(rows[::2],rows[1::2]):print('source',b['i'],100*(1-c['cpu']/b['cpu']))
    print('hit %',100*sum(t['hits'] for t in rows)/sum(t['probes'] for t in rows))
def audit(i,run):
    assert not any(k.startswith(('NINE_','P1_','GEO_')) for k in os.environ)
    src=gzip.decompress((root/f'{i}-base.gz').read_bytes())
    h,*game,end=map(json.loads,src.splitlines())
    selected=[r for r in game if r['turn'] in {0,60,120,next(t['turn'] for t in game if t['terminal'])}]
    assert len(selected)==4
    result=[]
    for arm in ['off','cache_verify']:
        p=root/f'{i}-{arm}-audit.gz'
        if run:
            start=time.monotonic()
            before=resource.getrusage(resource.RUSAGE_CHILDREN)
            child=subprocess.run(['prlimit','--cpu=300:300','--as=2147483648:2147483648','--',Path(sys.argv[2]).resolve()/'full-audit',
                    h['args'][0],'A','probe'],input=src,stdout=subprocess.PIPE,env=dict(os.environ,GEO_MODE=arm))
            u=resource.getrusage(resource.RUSAGE_CHILDREN)
            with (root/'audit.jsonl').open('a') as f:
                print(json.dumps(dict(i=i,arm=arm,cpu=u.ru_utime+u.ru_stime-before.ru_utime-before.ru_stime,
                                      wall=time.monotonic()-start,status=child.returncode)),file=f)
            child.check_returncode()
            p.write_bytes(gzip.compress(child.stdout,mtime=0))
        hdr,*ts,last=map(json.loads,gzip.open(p))
        assert hdr==dict(h,probe=True)
        assert all(last[k]==end[k] for k in ('pieces','cleared','status'))
        for b,t in zip(selected,ts,strict=True):
            assert stable(b)=={k:v for k,v in stable(t).items() if k not in ('draw','top')},(i,arm,t['turn'])
        if arm=='off':plain=ts
        else:
            for x,y in zip(plain,ts,strict=True):
                assert stable(x)==stable(y)
                g=y['geo']
                assert g['calls']==g['checked']>0
                scores=y['draw']['scores']
                result.append(dict(i=i,turn=y['turn'],remaining=y['remaining'],g=y['g'],hold=y['hold'],
                    checked=g['checked'],probes=g['probes'],hits=g['hits'],bypass=g['bypass'],
                    top=len(y['top']),score_vectors=len(scores),scores=sum(len(s) for _,s in scores)))
    return result
if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else 'check'
    assert mode in ('live','games','run','check')
    games(mode=='live')
    if mode in ('check','run'):
        rows=audit(0,mode=='run')+audit(1,mode=='run')
        table('audit.csv',rows)
        print({k:sum(r[k] for r in rows) for k in ('checked','probes','hits','top','score_vectors','scores')})
