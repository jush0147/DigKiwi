"""Time from the median of three calls per position. Cluster by source game."""
from collections import Counter,defaultdict
import csv,gzip,json,sys
from pathlib import Path
import numpy as np

def metrics(ms):
    if not len(ms):return {}
    d={'count':len(ms),'mean_ms':float(np.mean(ms)),'total_ms':float(np.sum(ms))}
    for p in [50,95,99,100]:
        d['p%d_ms'%p]=float(np.percentile(ms,p,method='inverted_cdf'))
    for cut in [50,100,250]:d['over_%d'%cut]=int(np.sum(ms>cut))
    return d

def summarize(folder):
    fresh=(folder/'draw.json').exists()
    by=defaultdict(lambda:defaultdict(list))
    ref=defaultdict(list)
    for r in csv.DictReader((folder/'timing.csv').open()):
        by[r['mode']][int(r['game']),int(r['locked'])].append(r)
    for r in csv.DictReader((folder/'reference.csv').open()):
        ref[int(r['game']),int(r['locked'])].append(r)
    ids=list(by['full'])
    games=32 if fresh else 36
    counts=Counter()
    tags=[]
    for k in ids:
        d=by['defer'][k][0]
        t=d['pick'] if d['pick'] in ['open','zero'] else 'certified'
        counts[t]+=1
        tags.append(t)
        if t=='certified':
            counts['initial_24_stop']+=int(d['all24'])
            counts['paused']+=int(int(d['deferred'])>=0)
            counts['resumed']+=int(d['retry'])
            counts['no_initial_24_stop']+=int(not int(d['all24']))
            counts['changed_root']+=int(d['pick']!=by['full'][k][0]['pick'])
            hot=next(v for v in ref[k] if v['move']==d['pick'])
            counts['partial_witness']+=int(int(d['bits']).bit_count()<int(hot['F']))
            counts['single_live']+=int(len(ref[k])==1)
            counts['multiple_live']+=int(len(ref[k])>1)
    times={}
    report=dict(positions=len(ids),games=games,roots=sum(map(len,ref.values())),counts=counts,modes={})
    for name,v in by.items():
        assert list(v)==ids
        assert all(len(v[k])==(1 if name in ('forward','reverse') else 3) for k in ids)
        m=times[name]=np.array([np.median([int(x['ns']) for x in v[k]])*1e-6 for k in ids])
        row=report['modes'][name]=dict(overall=metrics(m))
        for tag in ('certified','zero','open'):
            row[tag]=metrics(m[np.array(tags)==tag])
        row['work']={field:sum(int(v[k][0][field]) for k in ids) for field in ['states','offers','checks','bfs','triples']}
        row['worst']=list(ids[int(m.argmax())])
    cols=['full','cap','defer']
    sums=np.zeros((games,3))
    output=[]
    for game in range(games):
        which=np.array([k[0]==game for k in ids])
        sums[game]=[np.sum(times[n][which]) for n in cols]
        d=dict(game=game,positions=int(sum(which)),certified=int(sum(which&(np.array(tags)=='certified'))))
        d.update({n+'_ms':sums[game,j] for j,n in enumerate(cols)})
        if fresh:
            raw=gzip.decompress((folder/f'{game:02}.jsonl.gz').read_bytes())
            end=json.loads(raw.splitlines()[-1])
            d.update(seed=end['seed'],baseline_status=end['status'],baseline_pieces=end['pieces'])
        output.append(d)
    with (folder/'by_game.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(output[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(output)
    if fresh:
        ids_boot=np.random.default_rng(154155).integers(games,size=(10000,games))
        draws=sums[ids_boot].sum(axis=1)
        report['baseline_status']=dict(Counter(r['baseline_status'] for r in output))
    for j,label in enumerate(cols[:2]):
        ratios=dict(ratio=sums[:,2].sum()/sums[:,j].sum(),
                    faster_games=int(sum(sums[:,2]<sums[:,j])),
                    slower_positions=int(sum(times['defer']>times[label])))
        if fresh:
            ratios['ci95']=np.quantile(draws[:,2]/draws[:,j],[.025,.975]).tolist()
        report['defer_over_'+label]=ratios
    (folder/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['counts'],report['defer_over_full'],report['defer_over_cap'])
    for name,d in report['modes'].items():print(name,d['overall'])

if __name__=='__main__':summarize(Path(sys.argv[1]))
