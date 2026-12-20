"""Historical diagnostics and source identity checks. No formal games."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import statistics as st
import subprocess

SPRINT='81bf012396b059ce292179c334d13632c4eff054'
DEPLOY='ff9b9571b5ac2acb627f7abac55d46a08b6bf3bc'
PANEL='1e1ec6bae82e35f8843e64e802febe4a801a1ef6'


def source(commit,file):
    return subprocess.check_output(['git','show',commit+':'+file])


def summary(rows):
    a,b=zip(*[(int(t['pieces']),int(t['other'])) for t in rows])
    def stats(x):
        return dict(mean=st.mean(x),median=st.median(x),best=min(x),
                    **{f'le{k}':sum(p<=k for p in x) for k in (175,170,167,165,159)})
    return dict(n=len(a),sprint=stats(a),wide_v2=stats(b),wins=sum(i<j for i,j in zip(a,b)),
                ties=sum(i==j for i,j in zip(a,b)),losses=sum(i>j for i,j in zip(a,b)))


def history(folder,binary,cache):
    subprocess.run(['git','diff','--exit-code',SPRINT,DEPLOY,'--','block-stacker','support','models',
                    'blockfish-engine/src/bin/play.rs','Cargo.lock'],check=True)
    calibration=json.loads(source(SPRINT,'research/extreme/calibration.json'))
    ids=sorted({v['seed'] for v in [calibration['reference'],*calibration['games']]})
    (folder/'calibration_seeds.json').write_text(json.dumps(ids,indent=2)+'\n')
    r=list(csv.DictReader(source(SPRINT,'research/extreme/results/games.csv').decode().splitlines()))
    other={v['seed']:v for v in csv.DictReader(source(PANEL,'research/wide_panels/results/history.csv').decode().splitlines())
           if v['panel']=='B'}
    assert len(r)==len(other)==386 and {v['seed'] for v in r}==set(other)
    for v in r:
        x=other[v['seed']]
        assert x['previous_pieces']==v['pieces'] and x['previous_status']=='finish'
        assert x['matching_holes']==x['seen_holes']=='100' and x['matching_pieces']==x['seen_pieces']
        assert (int(v['gate'])==13)==(x['reason']=='saved')
        v['other']=x['current_pieces']
    groups={'all':r,'pass':[v for v in r if int(v['gate'])==13],
            'audit':[v for v in r if int(v['gate'])<13],
            'before88':[v for v in r if int(v['gate'])<10],
            'last3':[v for v in r if 10<=int(v['gate'])<13]}
    groups.update({f'gate{i}':[v for v in r if int(v['gate'])==i] for i in range(13)})
    report={k:summary(rows) for k,rows in groups.items()}
    (folder/'historical.json').write_text(json.dumps(report,indent=2)+'\n')
    refs={}
    for arm,seed,ref in [('sprint','4178226060909997688',(SPRINT,'research/extreme/results/best.jsonl.gz')),
                         ('wide_v2','14235046517448194451',(PANEL,'research/wide_panels/results/best-B.jsonl.gz')),
                         ('flux','15818451016100473251',None)]:
        exe=binary/('sprint-play' if arm=='sprint' else 'windows-play')
        cmd=[exe,'--strategy',arm,'--seed',seed,'--trace']+([] if ref else ['--uniform'])
        raw=(cache/('ref.'+arm)).read_bytes() if cache else subprocess.check_output(cmd)
        *moves,end=map(json.loads,raw.splitlines())
        if ref:
            *expected,finish=map(json.loads,gzip.decompress(source(*ref)).splitlines())
            assert end==finish
            assert all(dict(x,wall_us=0)==dict(y,wall_us=0) for x,y in zip(moves,expected,strict=True))
        else:
            legacy=map(json.loads,source(DEPLOY,'deploy/evidence/flux-2pps.jsonl').splitlines())
            assert [t['decision'] for t in moves]==[t['decision'] for t in legacy if t['event']=='decision']
        refs[arm]=dict(end,keys=sum(len(t['decision']['inputs']) for t in moves))
    (folder/'preflight.json').write_text(json.dumps(refs,indent=2)+'\n')
    print(refs)
    for k in ['all','audit','before88','last3']:
        print(k,report[k])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    p.add_argument('--cache',type=Path)
    history(**vars(p.parse_args()))
