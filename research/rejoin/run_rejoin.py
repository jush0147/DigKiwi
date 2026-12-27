"""Run all historical diagnostics and conditional calculations. No seeds drawn."""
import search,windows,pairs,peek,twins,messages,early,late,disclosure,replays,rejoin_audit
from cases import *
from itertools import groupby

def count(dst):
    out={}
    for label in ['all','free','r1','r2']:
        rows=list(csv.DictReader((dst/(label+'.csv')).open()))
        assert not any(r['result'] not in ['route','progress','refill','no'] for r in rows)
        groups=[list(group) for key,group in groupby(rows,lambda a:(a['panel'],a['i'],a['t'],a.get('arm')))]
        if label in ('all','r1'):
            for g in groups:
                # Appending the actual continuation is always a solution.
                for x,y in zip(g,g[1:]):
                    assert x['result']!='route' or y['result']=='route'
        def summary(groups):
            prior=Counter()
            for group in groups:
                for r in group:
                    if r['result']=='route':
                        prior[int(r['horizon'])]+=1
                        break
            return dict(events=len(groups),progress=sum(int(g[-1]['d'])>=int(g[-1].get('n',1)) for g in groups),
                        joined=sum(prior.values()),first=prior)
        out[label]=dict(total=summary(groups),rows=Counter(r['result'] for r in rows))
        for panel in ['dev','blind']:
            sub=[g for g in groups if g[0]['panel']==panel]
            out[label][panel]=summary(sub)
            if label in ('r1','r2'):
                out[label][panel+'_pick']=summary([g for g in sub if int(g[0]['picked'])])
    def readrows(name):
        return list(csv.DictReader((dst/(name+'.csv')).open()))
    win=readrows('windows')
    assert all(bool(int(r['lower']))==bool(int(r['upper'])) for r in win)
    out['windows']=dict(considered=len(win),dig_now=sum(int(r['lower'])>0 for r in win),
        games=len({(r['panel'],r['i']) for r in win}))
    pairs=readrows('pair')
    assert len({(r['panel'],r['i'],r['t']) for r in pairs})==len(pairs)==out['free']['total']['first'][2]
    out['pair']=dict(same=sum(r['late']==r['early'] for r in pairs),
          more_if_early=sum(int(r['early'])>int(r['late']) for r in pairs),
          more_if_late=sum(int(r['early'])<int(r['late']) for r in pairs),
          counts=Counter(r['late']+'-'+r['early'] for r in pairs))
    peeks=readrows('peek')
    out['peek']=dict(roots=len({(r['panel'],r['i'],r['t']) for r in peeks}),cells=len(peeks),
        positive=sum(int(r['tall_hi'])>0 for r in peeks),
        strict=sum(int(r['tall_lo'])>int(r['short_hi']) for r in peeks))
    (dst/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out,flush=True)

def run(b,d):
    d.mkdir(parents=True,exist_ok=True)
    search.run(b,d/'r1.csv',50000000,10,['full'])
    search.run(b,d/'r2.csv',50000000,10,['full','loose'])
    windows.run(b,d/'all.csv',1000000,6,['full'])
    windows.run(b,d/'free.csv',1000000,6,['full','loose'])
    pairs.inspect(b,d/'pair.csv')
    assert not pairs.independent(b,d/'pair.csv')
    peek.probe(b,d)
    count(d)
    twins.evaluate(b,d)
    messages.tables(b,d)
    messages.code(d)
    for level in (1,2):
        early.collect(b,d,level)
        late.solve(b,d,level)
        disclosure.timing(b,d,level)
    rejoin_audit.audit(d)
    replays.example(d)
    replays.schedules(d)
    for k in ('windows','all','free'):
        path=d/(k+'.csv')
        dump(d/(k+'.csv.gz'),path.read_bytes())

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
