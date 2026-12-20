"""Progress in selected strata. Use only previously completed paired histories."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from history import PANEL,SPRINT,source


def strata(output):
    def rows(commit,path):
        return list(csv.DictReader(source(commit,path).decode().splitlines()))
    s=rows(SPRINT,'research/extreme/results/games.csv')
    w={r['seed']:r for r in rows(PANEL,'research/wide_panels/results/games.csv') if r['panel']=='B'}
    assert len(s)==386 and len(set(r['seed'] for r in s))==386
    groups={'all':range(14),'pass':[13],'audit':range(13),'before88':range(10),'last3':range(10,13)}
    groups.update({f'gate{i}':[i] for i in range(13)})
    results={}
    for k,gates in groups.items():
        pairs=[(r,w[r['seed']]) for r in s if int(r['gate']) in gates]
        assert all(b['status']=='finish' and b['history'] in ('saved','saved_audit') for _,b in pairs)
        def gap(field):
            return mean(int(a[field])-int(b[field]) for a,b in pairs)
        diffs={f'd{t}':gap(f'd{t}') for t in (24,56,112,140,150,159)}
        result=dict(n=len(pairs),lead=diffs,closing=diffs['d159']-diffs['d112'],pieces=gap('pieces'))
        for threshold in (175,170,167,165,159):
            hits=[(int(a['pieces'])<=threshold,int(b['pieces'])<=threshold) for a,b in pairs]
            result[f'le{threshold}']=dict(sprint_only=hits.count((True,False)),
                both=hits.count((True,True)),wide_only=hits.count((False,True)))
        results[k]=result
    # Stress test only. Kish's weight-only effective size is a concentration
    # measure and ignores any variance reduction from stratification.
    counts=json.loads(source(SPRINT,'research/extreme/results/summary.json'))['counts']
    assert len(counts)==14 and sum(counts)==33554432
    strata=[results[f'gate{i}'] for i in range(13)]+[results['pass']]
    def concentration(sizes):
        total=sum(sizes)
        return dict(population=total,rows=sum(r['n'] for r in strata[:len(sizes)]),
            kish=total**2/sum(c*c/r['n'] for c,r in zip(sizes,strata)),
            gate0_mass=counts[0]/total,late_reject_mass=sum(counts[10:13])/total,
            pieces_weighted_check=sum(c*r['pieces'] for c,r in zip(sizes,strata))/total)
    results['weights']=dict(counts=counts,audit=concentration(counts[:-1]),all=concentration(counts))
    output.write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    strata(**vars(p.parse_args()))
