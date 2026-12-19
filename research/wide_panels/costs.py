"""Derive CPU totals and concurrent wall-time unions from original task clocks."""
from pathlib import Path
import sys
from analyse import add_csv, cost
from games import load
from panels import HERE,N,save


def report(root,output):
    pre=load(root/'check/preflight.json')
    pilot=load(root/'check/calibration.json')
    reverse=load(output/'reverse.json')['results']
    groups={}
    for phase in ['shards','control','saved','complete','confirm']:
        rows=[load(file) for file in sorted((root/phase).glob('*.json'))]
        for row in rows:
            if phase=='control':
                p=row['tag'][0]
            else:
                p=row['spec']['panel']
            label=row['spec']['reason'] if phase=='complete' else phase
            groups.setdefault(label,[]).append(dict(row,panel=p))
    groups['reverse']=reverse
    repeat=load(output/'repeat.json')
    groups['repeat']=[dict(repeat,panel=repeat['spec']['panel'])]
    phases=[]
    for panels in ('A','B','AB'):
        base={k:[x for x in v if x['panel'] in panels] for k,v in groups.items()}
        work=dict(base)
        work['screen_pass']=base['shards']+base['pass']
        work['study']=sum(base.values(),[])
        for k,items in work.items():
            times=cost(items)
            phases.append(dict(panel=panels,phase=k,**times,
                               **{name+'_per_million':v*1e6/(N*len(panels)) for name,v in times.items()
                                  if name in ('wall_s','cpu_s')}))
    add_csv(output/'costs.csv',phases)
    official=sum(groups.values(),[])
    # The two pilots were concurrent and both were wholly inside the pre-play
    # history reruns. Their shell 'time' files record elapsed durations.
    all_runs=cost(official+[pre])
    all_runs['cpu_s']+=sum(pilot[p]['cpu_s'] for p in 'AB')
    all_runs['n']+=2
    save(output/'timing.json',dict(study=cost(official),with_pilot_preflight=all_runs,
                                   pilot_cpu_s=sum(pilot[p]['cpu_s'] for p in 'AB'),
                                   preflight_cpu_s=pre['cpu_s'],
                                   start=min(v['start'] for v in official),end=max(v['end'] for v in official)))


if __name__=='__main__':
    assert __debug__
    report(Path(sys.argv[1]),Path(sys.argv[2]))
