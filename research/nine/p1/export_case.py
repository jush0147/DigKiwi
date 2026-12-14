"""Export Astra's old selected case and retest only its nine negative branches."""
from pathlib import Path
import json,sys,subprocess,gzip,hashlib,resource,time
here=Path(__file__).resolve().parent
src=here.parent/'tiebreak'
bin=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(src))
from run import complete,history,check_bags,same
from tree import read
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def query(req):
    start=time.monotonic()
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    a=subprocess.run(['prlimit','--as=805306368:805306368','--cpu=20:20','--',bin/'astra_p1'],
        input=json.dumps(req).encode(),capture_output=True)
    v=resource.getrusage(resource.RUSAGE_CHILDREN)
    item=json.loads(a.stdout) if a.returncode==0 else dict(status="UNKNOWN",reason=f"exit {a.returncode}")
    return dict(req=req,**item,cpu_s=v.ru_utime+v.ru_stime-u.ru_utime-u.ru_stime,wall_s=time.monotonic()-start)
def main():
    old=json.loads((src/'upper.json').read_text())
    tree=json.loads((src/'tree.json').read_text())
    root,*base,end=read('extra-40-1.gz')
    prefix=list(history(base[:6]))[-1]
    assert len(prefix)==12 and base[5]['hold']=='Z'
    case=dict(schema="astra-p1/1",case="layers/rescue/19-M:6",family="development-selected",
        snapshot="460739404eadeb969ff60ebcf39203505ff8e255",goal="finite",g=6,r=6,w=3,
        global_100L=None,budget=9,locks=5,history=prefix,entry={k:v for k,v in base[5].items() if k not in ('nodes','layer','path')},
        replay_only=dict(seed=root['args'][0],prefix=[t['path'] for t in base[:5]]),
        rules="Stacker Jstris 180, finite 9; uniform independent remaining bag and next bag",
        memory="committed root, observed bag end at lock 7, new bag head at lock 9; no policy RNG",
        fallback="Nine Deep M from current observation, each lock, zero credited mass on unproven branches",
        action="ordered pre-HD inputs then HD",policies=[],hashes={p:sha(p) for p in (
            'support/guideline.json','block-stacker/src/ruleset.rs','block-stacker/src/stacker.rs',
            'research/nine/nine.json','blockfish-engine/src/ai/beam.rs','research/nine/tiebreak/tree.json',
            'research/nine/tiebreak/upper.json','blockfish-engine/examples/astra_p1.rs')})
    negative=[]; choices={}; targets={}; positive=[]
    for r in tree:
        p,o,c=r['pick'],r['order'],r['head']
        h,*ts,end=read(f"extra-{p}-{int(o=='IS')}.gz")
        assert same(ts[5],base[5]) and list(history(ts[:6]))[-1]==prefix
        assert [x['path'] for x in ts[:5]]==case['replay_only']['prefix']
        assert h['stream'][12:14]==o and ts[8]['draws']==15
        plan=[t['path'] for t in ts[5:8]]
        route=r['result']['route']
        branch=dict(pick=p,order=o,head=c,mass="1/14",actions=plan+(route or []),
                    residual="finish" if route else "fallback",status="FOUND" if route else "UNKNOWN")
        for k,path in enumerate(branch['actions']):
            public=(prefix+o+c)[:12+k]
            assert choices.setdefault((p,k,public),path)==path
        branch['D']=6 if route else None
        branch['Z']=len(branch['actions'])-6 if route else None
        if not route:
            matches=[x for x in old if (x['pick'],x['order'],x['head'])==(p,o,c)]
            assert {x['spawn'] for x in matches}==set("IOTSZJL")-{c} and len(matches)==6
            t=ts[6]
            req=dict(rows=t['rows'],g=t['g'],hold=t['hold'],stream=list((prefix+o+c)[7:]),deadline=0,finite=True)
            assert t['draws']==13 and set(t['deadline'])=={' '} and t['hold']
            for x in matches:
                assert all(x['req'][a]==req[a] for a in ('rows','g','hold'))
                assert x['req']['stream'][:8]==req['stream']
            ans=query(req)
            print(p,o,c,ans['status'],ans['reason'],ans.get('calls'),round(ans['cpu_s'],3),flush=True)
            negative.append(dict(pick=p,order=o,head=c,**ans))
            branch['status']=ans['status']
        else:
            assert len(route)<=6
            t=ts[6]
            control=query(dict(rows=t['rows'],g=t['g'],hold=t['hold'],stream=list((prefix+o+c)[7:]),deadline=0,finite=True))
            assert control["reason"]=="relaxed path",control
            positive.append(dict(pick=p,order=o,head=c,**control))
            for spawn in sorted(set("IOTSZJL")-{c}):
                stream=complete(prefix+o+c+spawn,"tree-audit")
                check_bags(stream)
                req=dict(stream=stream,prefix=case['replay_only']['prefix']+branch['actions'])
                raw=subprocess.check_output(['prlimit','--cpu=20:20','--as=805306368:805306368','--',bin/'astra_9l',*h['args']],input=json.dumps(req).encode())
                meta,*moves,last=map(json.loads,raw.splitlines())
                assert last['status']=='finish' and len(moves)==len(req['prefix'])<=14
                assert all(t['nodes']==0 for t in moves) and same(moves[5],base[5])
                assert stream.startswith(list(history(moves))[-1])
                subprocess.run([bin/'astra_9l','--replay'],input=raw,check=True)
                if p==40 and o=='IS':
                    target=[dict(rows=t['rows'],g=t['g'],held="IOTSZJL".index(t['hold'])) for t in moves[6:]]
                    assert targets.setdefault(c,target)==target
        case['policies'].append(branch)
    assert len(negative)==9 and len({(r['pick'],r['order'],r['head']) for r in case['policies']})==28
    for extra in [dict(limit=0),dict(deadline=1),dict(finite=False)]:
        assert query(dict(negative[0]['req'],**extra))['status']=='UNKNOWN'
    for file,data in [('case',case),('negative',negative),('targets',targets),('positive_controls',positive)]:
        (here/f'{file}.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':main()
