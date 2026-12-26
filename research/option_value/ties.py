"""Exploratory controls. Integrate all balanced optimal tie assignments exactly."""
from collections import defaultdict
from paired_stats import csv,json,Path,sys,interval,table,gzip
import numpy as np

def run(src,dst):
    groups=defaultdict(list)
    for r in csv.DictReader((src/'worlds.csv').open()):
        if int(r['world']):groups[int(r['i'])].append(r)
    rows=[]
    for i,group in groups.items():
        m=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))['menu']
        u,v=m['counts']
        pos=sum(a>b for a,b in zip(u,v))
        ties=sum(a==b for a,b in zip(u,v))
        share=(6-pos)/ties if ties else 0
        fixed=.5 if sum(u)==sum(v) else float(sum(u)>sum(v))
        d=dict(i=i,ties=ties,share=share)
        for key in ['ideal','joint','d10','d24']:
            obs=[]
            for r in group:
                chosen=1-int(r['match_arm'])
                diff=(float(r['match_'+key])-float(r['reverse_'+key]))*(2*chosen-1)
                strict=int(r['delta'])>0
                prob=chosen if strict else share
                obs.append([prob,(prob-.5)*diff,(chosen-fixed)*diff,(chosen-.5)*diff*strict,
                            (chosen-.5)*diff*(not strict)])
            mean=np.mean(obs,axis=0)
            assert abs(mean[0]-.5)<1e-8
            for j,n in enumerate(['random_tie','vs_fixed','strict_part','tie_part']):
                d[n+'_'+key]=float(mean[j+1])
        rows.append(d)
    table(dst/'ties.csv',rows)
    stats={k:interval([r[k] for r in rows]) for k in list(rows[0])[3:]}
    print({k:v for k,v in stats.items() if k.endswith('_d24')})
    (dst/'ties.json').write_text(json.dumps(stats,indent=2)+'\n')

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
