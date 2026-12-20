"""Exploratory splits of actual routes against three fixed historical paths."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path

from draw import ARMS,N
from history import SPRINT,PANEL,DEPLOY,source


def milestones(folder):
    ref={}
    for a,commit,f in [('sprint',SPRINT,'research/extreme/results/best.jsonl.gz'),
                       ('wide_v2',PANEL,'research/wide_panels/results/best-B.jsonl.gz'),
                       ('flux',DEPLOY,'deploy/evidence/flux-2pps.jsonl')]:
        blob=source(commit,f)
        turns=map(json.loads,(gzip.decompress(blob) if f.endswith('.gz') else blob).splitlines())
        progress={x['observation']['locked']:100-x['observation']['remaining']
                  for x in turns if 'observation' in x}
        if a=='flux':
            assert set(progress)==set(range(159))
            progress[159]=100
        ref[a]=[progress[t] for t in [56,104,159]]
    assert ref['flux']==[34,64,100]
    with (folder/'paired.csv').open() as f:
        rows=list(csv.DictReader(f))
    def phases(row):
        x,y,z=(int(row[k]) for k in ('D56','D104','D159'))
        return (x,y-x,z-y)
    result={'reference_digs':ref}
    for arm in ARMS:
        segments=[phases(r) for r in rows if r['arm']==arm]
        assert len(segments)==N
        thresholds=(34,30,36)
        tally=Counter(''.join(str(int(x>=y)) for x,y in zip(v,thresholds)) for v in segments)
        pairs=[(x+y,z) for x,y,z in segments]
        result[arm]=dict(front=sum(x>=64 for x,z in pairs),back=sum(z>=36 for x,z in pairs),
                         together=sum(x>=64 and z>=36 for x,z in pairs),
                         max_front=max(x for x,z in pairs),max_back=max(z for x,z in pairs),
                         max_together=max(x+z for x,z in pairs),
                         phase_hits=[sum(x>=cut for x in col) for col,cut in zip(zip(*segments),thresholds)],
                         combinations=dict(sorted(tally.items())))
    # Same opening, different boards. Compare leads without any reselection.
    for x in (56,104,112):
        groups={}
        def vector(a):
            return {r['seed']:(int(r[f'D{x}']),int(r['D159']),int(r['penalty']))
                    for r in rows if r['arm']==a}
        s,w=vector('sprint'),vector('wide_v2')
        for k in s:
            d,t,p=[i-j for i,j in zip(s[k],w[k])]
            tag='sprint' if d>0 else ('equal' if d==0 else 'wide_v2')
            c=groups.setdefault(tag,Counter())
            c['n']+=1
            c['sprint_ahead_at_159' if t>0 else ('tied_at_159' if t==0 else 'wide_ahead_at_159')]+=1
            c['sprint_won' if p<0 else ('tied' if p==0 else 'wide_won')]+=1
        result[f'leader_at_{x}']=groups
    (folder/'milestones.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    milestones(**vars(p.parse_args()))
