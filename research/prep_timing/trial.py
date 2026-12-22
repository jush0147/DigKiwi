"""Frozen paired study. Run from research/prep_timing with normal Python."""
from pathlib import Path
import sys,lzma,json,statistics,math,subprocess
from fractions import Fraction as F
from collections import Counter
sys.path.insert(0,'../visible_bridges')
import study
from positions import rows
from measure import read,save,summary
T=Path('target')
def main():
    assert __debug__
    T.mkdir(exist_ok=True)
    seeds=Path('seeds.txt').read_text().splitlines()
    assert len(seeds)==len(set(seeds))==96
    subprocess.run(['cargo','build','--locked','--release'],check=True)
    if '--generate' in sys.argv:
        study.generate(seeds)
        f=T/'fresh.xz'
        if Path('fresh.xz').exists():
            assert lzma.open(f).read()==lzma.open('fresh.xz').read()
    else:f=Path("fresh.xz")
    games=study.audit(f,seeds)
    roots=T/'trial.in'
    with roots.open('w') as dst:
        for p in rows([f]):print(json.dumps(p,separators=(',',':')),file=dst)
    with (T/'trial.out').open('w') as out:
        subprocess.run(['bash','batch.sh',str(roots)],stdout=out,check=True,timeout=1200)
    with (T/'trial.checks').open('w') as out:
        subprocess.run(['bash','-c','set -eo pipefail; paste target/trial.in target/trial.out | target/release/replay'],
                       stdout=out,check=True,timeout=900)
    data=read(roots,T/'trial.out')
    save(data,T/'trial.csv')
    (T/'solutions.xz').write_bytes(lzma.compress((T/'trial.out').read_bytes(),preset=3))
    summary(data)
    keys=list(data[0])[8:-3]
    for i,r in enumerate(games):
        items=[v for v in data if int(v['id'].split('.')[1])==i]
        r['eligible']=len(items)
        for k in keys:r[k]=sum((F(v[k],v['den']) for v in items),F())
    assert sum(r['eligible'] for r in games)==len(data)
    save(games,T/'games.csv')
    print('all games',len(games),dict(Counter(r['status'] for r in games)))
    print('max 159/161',*[sum(r['status']=='finish' and r['pieces']<=k for r in games) for k in (159,161)])
    print('eligible games',sum(r['eligible']>0 for r in games))
    def report(k,v):
        av=statistics.mean(v);rad=1.96*statistics.stdev(v)/math.sqrt(len(v))
        print(k,sum(x>0 for x in v),float(av),av-rad,av+rad)
    for k in keys:report(k,[r[k] for r in games])
    for a,b in [('all','no_voluntary'),('actual','actual_no_vol'),('all','late'),('all','wait'),
                ('all','no_refill'),('all','single'),('all','early'),('oracle_r','all'),
                ('all','blind'),('all','hole'),('all','actual'),('all','old_all')]:
        report(a+'-'+b,[r[a]-r[b] for r in games])
if __name__=='__main__':main()
