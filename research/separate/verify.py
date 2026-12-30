"""Second movement implementation and independent check of the cover sizes."""
import csv,sys,gzip,json,itertools
from pathlib import Path
from collections import Counter
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'attainable'))
from second import Replay

def replay(o,steps,mode=''):
    state=Replay(o)
    hold=o['hold']
    for t,(p,s) in enumerate(zip([o['current'],*o['next']],steps)):
        assert len(s['keys'])<=40
        hold=state.play(p,hold,s)
        if mode and t==1:
            assert state.remaining<o['remaining']
            if mode=='clean':assert sum(map(int.bit_count,s['cap']))<=sum(map(int.bit_count,o['rows'][o['garbage_rows']:]))
    return '/'.join(map(str,[o['remaining']-state.remaining,state.g,hold,*steps[-1]['cap']]))

def check_routes(d):
    n=0
    x=json.loads((d/'examples.json').read_bytes())
    for a in x['aliases']+[x['synthetic']]:
        ends={replay(a['o'],steps)for steps in a['paths']}
        assert len(ends)==1 and ('end'not in a or a['end'] in ends)
        n+=2
    for a in x['joint']['triangle']:
        assert {replay(x['joint']['o'],steps)for steps in a['paths']}=={a['end']}
        n+=2*len(a['paths'])
    for ex in x['controls']:
        for j,goal in enumerate(ex['expected']):
            assert replay(ex['o'],ex['steps'][:j+1])==goal
        n+=len(ex['steps'])
    prior=None
    witnesses=json.load(gzip.open(d/'routes.json.gz'))
    for r in witnesses:
        i,t=r['i'],r['t']
        if i!=prior:
            game=[json.loads(v)['observation']for v in gzip.open(here.parent/'return_path/blind'/f'{i:02}.jsonl.gz')if b'"observation"' in v]
            prior=i
        assert len(r['steps'])==6
        end=replay(game[t],r['steps'],r['mode'])
        goal=game[t+6]
        a=goal['rows'][goal['garbage_rows']:]
        while a and not a[-1]:a.pop()
        assert end=='/'.join(map(str,[game[t]['remaining']-goal['remaining'],goal['garbage_rows'],goal['hold'],*a]))
        n+=6
    return n

def check_sets(d,windows):
    # Instead of JS branch-and-bound, try all small choices after mandatory units.
    count=0
    for row in json.load(gzip.open(d/'sets.json.gz')):
        w=windows[row['i'],row['t']]
        for mode in ['any','dig','both','clean']:
            if mode not in row:continue
            x=row[mode]
            raw=set(map(int,x['masks']))
            sets=raw
            for k in range(1,len(row['letters'])+1):
                if k>1:sets=sets|{a&b for a in sets for b in raw if a&b}
                if k not in (1,len(row['letters'])):continue
                need=sum(a for a in sets if a.bit_count()==1)
                left=[a for a in sets if not a&need]
                bits=[1<<j for j in range(len(row['first'])) if any(a>>j&1 for a in left)]
                chosen=int(x['single'if k==1 else 'joint'])
                assert all(a&chosen for a in sets)
                assert chosen.bit_count()==w[mode+('_min1'if k==1 else '_min')]
                for r in range(chosen.bit_count()-need.bit_count()):
                    for select in itertools.combinations(bits,r):
                        assert any(not a&sum(select)for a in left)
                count+=1
    return count

def summarize(d):
    def read(name):
        with (d/(name+'.csv')).open()as f:return list(csv.DictReader(f))
    windows={(int(a['game']),int(a['turn'])):{k:int(v)for k,v in a.items()}for a in read('windows')}
    assert len(windows)==3677
    stats={k:(max if k.endswith('_max')else sum)(r[k]for r in windows.values())for k in next(iter(windows.values()))if k not in ('turn','game')}
    assert stats['first']==stats['proofs']==stats['privateNext']
    result=dict(windows=len(windows),stats=stats,locks_replayed=check_routes(d),covers_checked=check_sets(d,windows))
    data=read('history')
    panel=read('panel')
    bud=read('panel_budget')
    assert len(panel)==len(bud)==582
    for m in ('dig','clean'):
        cases=[]
        for r,v in zip(panel,bud):
            assert (r['game'],r['t'],r['mode'])==(v['game'],v['turn'],v['mode'])
            if r['mode']==m:cases.append((r,v))
        u,v,w=('digEither','digPlayed','didDig')if m=='dig'else ('anyGood','canFromPlayed','did')
        a=dict(returns=Counter(int(r['earliest'])for r,_ in cases),games=len({r['game']for r,_ in cases}),
               hit_games=len({r['game']for r,_ in cases if int(r['hit'])}),
               stages={k:sum(int(row[k])>0 for _,row in cases)for k in ['pairs','inventory','rows','nonnegative','packed']},
               supported=sum(int(r['loose'])for r,_ in cases),legal=sum(int(r['hit'])for r,_ in cases))
        for kind in ('Wide','Flux159'):
            sub=[r for r in data if (r['game']=='Flux159')==(kind=='Flux159')]
            a[kind]=[len(sub)]+[sum(int(r[k])for r in sub)for k in [u,v,w]]
            if kind=='Wide':assert a[kind][1]-a[kind][2]==len(cases)
            else:a['affected']=[int(r['t'])for r in sub if r[u]!=r[v]]
        result[m]=a
    for v in json.loads((d/'rejoin.json').read_bytes()):assert not v['loose']['ok']and not v['exact']['ok']
    assert all(not v[-2][-1]for v in json.loads((d/'budget.json').read_bytes()))
    print(json.dumps(result,indent=2))

if __name__=='__main__':summarize(Path(sys.argv[1]))
