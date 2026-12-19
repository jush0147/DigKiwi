"""Post-hoc verification of the whole study. No simulated moves are chosen here."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import struct
import sys

import games
from games import TARGETS,load,metrics
from panels import HERE, N, SIZE, SHARDS, save,sha
import preflight
import replay
import study

FREEZE='b0469d32800d110575efc62427259c2014e408da'
AREAS=['saved','complete','confirm']


def cost(rows):
    endpoints=sorted((r['start'],r['end']) for r in rows)
    finish,wall=0,0
    for a,b in endpoints:
        assert b>=a
        wall+=max(0,b-max(a,finish))
        finish=max(finish,b)
    return dict(n=len(rows),cpu_s=sum(r['cpu_s'] for r in rows),wall_s=wall,
                span_s=finish-endpoints[0][0] if endpoints else 0)


def score(group):
    values=sorted(r['pieces'] for r in group)
    return dict(n=len(group),best=min(values,default=None),histogram=dict(sorted(Counter(values).items())),
                hits={str(k):sum(x<=k for x in values) for k in TARGETS})


def add_csv(file,rows):
    with file.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def verify_shards(root,pre):
    stages,entry,shards,controls={},{},[],[]
    for panel in 'AB':
        data=bytearray()
        for j in range(SHARDS):
            tag=panel+f'{j:02}'
            r=load(root/'shards'/(tag+'.json'))
            env=r['env']
            assert env==dict(pre['env'],binaries=pre['builds'][0],rustflags=pre['flags'][0],
                             preflight=sha((root/'check/preflight.json').read_bytes()))
            assert r['start']>pre['end']
            raw=gzip.decompress((root/'shards'/(tag+'.bin.gz')).read_bytes())
            assert sha(raw)==r['sha256'] and study.check(raw)==(r['counts'],r['locks'])
            src=study.panel_block(tag)
            assert r['spec']==dict(tag=tag,panel=panel,begin=len(data),end_exclusive=len(data)+SIZE,input=sha(src))
            control=load(root/'control'/(tag+'.json'))
            assert control['screen_sha256']==sha(raw) and control['tag']==tag
            assert control['exe']==pre['builds'][1][preflight.EXE]
            assert control['locks']==r['locks'] and control['n']==SIZE-r['counts'][0]
            assert sum(control['hist'])==SIZE and sum(control['hist'][:234])==r['counts'][0]
            if j==0:
                assert control['opening_sha256']==pre['hist'][panel]
            for v in json.loads(raw[SIZE:]):
                i=v['i']
                seed=str(struct.unpack_from('<Q',src,8*i)[0])
                assert seed not in entry
                entry[seed]=v
            data.extend(raw[:SIZE])
            shards.append(r)
            controls.append(control)
        assert len(data)==N
        stages[panel]=data
    return stages,entry,shards,controls


def detail(records):
    times=sorted(m['wall_us'] for m in records[:-1])
    keys=[m['decision']['inputs'] for m in records[:-1]]
    tails=[len(k)-k.index('SD')-2 for k in keys if 'SD' in k]
    return dict(max_us=max(times),p99_us=times[(len(times)*99-1)//100],over250ms=sum(x>250000 for x in times),
                holds=sum('Hold' in k for k in keys),rot180=sum(k.count('Rot180') for k in keys),
                sonic=len(tails),after_sonic_max=max(tails,default=0),
                first_161_excluded=next((m['observation']['locked'] for m in records[:-1]
                                         if m['upper_161']<m['observation']['remaining']),None))


def verify_games(root,pre,stages,entry,selected):
    games_by_seed={}
    costs={area:[] for area in AREAS}
    expected={'saved':games.saved(),'complete':selected}
    for area in AREAS:
        if area=='confirm':
            expected[area]=[dict(panel=r['panel'],seed=r['seed'],index=r['index'],reason='confirm')
                            for r in games_by_seed.values() if r['pieces']<=175 or r['stage']==study.PASS
                            or r['seed'] in ('15818451016100473251','4178226060909997688')]
        files={s['panel']+str(s['index']):s for s in expected[area]}
        assert len(files)==len(expected[area])
        assert set(files)=={f.stem for f in (root/area).glob('*.json')}
        for tag,s in files.items():
            p,i,seed=s['panel'],s['index'],s['seed']
            stage=stages[p][i]
            meta=load(root/area/(tag+'.json'))
            assert s==meta['spec'] and meta['runner']==pre['builds'][int(area=='confirm')]['digkiwi-play']
            if area=='complete':
                assert stage==s['stage'] and ((stage==study.PASS)==(s['reason']=='pass'))
            blob=(root/area/(tag+'.jsonl.gz')).read_bytes()
            assert sha(blob)==meta['sha256']
            records=replay.decode(blob)
            replay.check(records)
            assert meta['game']==metrics(records) and records[-1]['seed']==seed
            if stage>0:
                v=entry[seed]
                assert v['stage']==stage and v['i']==i%SIZE
                assert v['path']==preflight.encode(records[:v['locks']])
                assert all(100-records[t]['observation']['remaining']==d for t,d,_ in v['marks'])
            if seed in games_by_seed:
                old=games_by_seed[seed]
                previous=replay.decode((root/old['archive']/(tag+'.jsonl.gz')).read_bytes())
                assert preflight.projection(previous)==preflight.projection(records)
                assert previous[-1]==records[-1]
                assert area!='saved'
                if area=='confirm':
                    old['confirmed']=True
                else:
                    old['selection']=s['reason']
            else:
                assert area!='confirm'
                games_by_seed[seed]=dict(panel=p,index=i,shard=p+f'{i//SIZE:02}',stage=stage,
                    archive=area,selection=s['reason'] if area=='complete' else '',
                    history=s['reason'] if area=='saved' else '',confirmed=False,
                    **meta['game'],**detail(records),sha256=meta['sha256'])
            costs[area].append(meta)
        print(area,len(files),'verified',flush=True)
    rows=list(games_by_seed.values())
    assert all(x['confirmed'] for x in rows if x['pieces']<=175 or x['stage']==study.PASS)
    return sorted(rows,key=lambda r:(r['pieces'],r['panel'],r['index'])),costs


def aggregate(panels,rows,shards,controls,costs):
    group=[x for x in rows if x['panel'] in panels]
    counts=list(map(sum,zip(*(s['counts'] for s in shards if s['spec']['panel'] in panels))))
    assert sum(counts)==len(panels)*N
    audit=[x for x in group if x['selection']=='audit']
    passes=[x for x in group if x['selection']=='pass']
    assert len(passes)==counts[-1]
    by_gate=[]
    for k,(t,floor) in enumerate(study.GATES):
        by_gate.append(dict(gate=k,lock=t,floor=floor,entered=sum(counts[k:]),rejected=counts[k],
                            passed=sum(counts[k+1:]),audit=score([x for x in audit if x['stage']==k])))
    history=[x for x in group if x['history']]
    work={k:[x for x in v if x['spec']['panel'] in panels] for k,v in costs.items()}
    work['screen']=[x for x in shards if x['spec']['panel'] in panels]
    work['control']=[x for x in controls if x['tag'][0] in panels]
    clocks={k:cost(v) for k,v in work.items()}
    clocks['study']=cost(sum(work.values(),[]))
    for c in clocks.values():
        for metric in ('cpu_s','wall_s'):
            c[metric+'_per_million']=1e6*c[metric]/sum(counts)
    return dict(seeds=sum(counts),admitted=sum(counts[1:]),gates=by_gate,
                locks=sum(x['locks'] for x in work['screen']),safe_stops=0,
                passed=score(passes),audit=score(audit),history=score(history),
                history_missed=score([x for x in history if x['stage']<study.PASS]),
                selected=score(passes+audit),union=score(group),
                overlap=len(passes)+len(audit)+len(history)-len(group),
                known_rejected=score([x for x in group if x['stage']<study.PASS]),
                v2_distinct_started=sum(counts[1:])+sum(x['stage']==0 for x in group),
                all_full_calls=sum(len(work[k]) for k in AREAS),
                full_decisions=sum(x['game']['pieces'] for k in AREAS for x in work[k]),
                over250ms=sum(x['over250ms'] for x in group),best=group[0],times=clocks)


def analyse(root,out):
    pre=load(root/'check/preflight.json')
    stages,entry,shards,controls=verify_shards(root,pre)
    prior=load(root/'selection.json')
    assert prior==study.schedule(root)
    rows,costs=verify_games(root,pre,stages,entry,prior)
    results={p:aggregate(p,rows,shards,controls,costs) for p in ('A','B','AB')}
    out.mkdir(parents=True,exist_ok=True)
    save(out/'selection.json',prior)
    save(out/'summary.json',dict(freeze=FREEZE,panels=results))
    add_csv(out/'games.csv',rows)
    add_csv(out/'stages.csv',[dict(panel=p,**{k:v for k,v in gate.items() if k!='audit'},
        audit=gate['audit']['n'],audit_best=gate['audit']['best'],**{'le'+k:v for k,v in gate['audit']['hits'].items()})
        for p in results for gate in results[p]['gates']])
    for p in 'AB':
        r=results[p]['best']
        name=p+str(r['index'])+'.jsonl.gz'
        data=(root/r['archive']/name).read_bytes()
        save(out/('best-'+p+'.jsonl.gz'),data)
        records=replay.decode(data)
        moves=[]
        for j,m in enumerate(records[:-1]):
            o=m['observation']
            d=m['decision']
            moves.append(dict(lock=j+1,cur=o['current'],hold=o['hold'],next5=''.join(o['next']),
                remaining_before=o['remaining'],remaining_after=records[j+1].get('observation',{}).get('remaining',0),
                upper161_before=m['upper_161'],piece=d['piece'],row=d['row'],col=d['column'],rot=d['rotation'],
                keys=' '.join(d['inputs']),wall_us=m['wall_us']))
        add_csv(out/('best-'+p+'.csv'),moves)
    for p,r in results.items():
        print(p,r['union'],r['times']['study'])


if __name__=='__main__':
    assert __debug__
    analyse(Path(sys.argv[1]),Path(sys.argv[2]))
