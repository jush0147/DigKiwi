"""Audit archived prefix tables, both replays, marginal streams and summary."""
from pathlib import Path
import gzip,json,sys,csv
from tapes import read
from bounds import starters
from report import run

src,tmp=map(Path,sys.argv[1:3])
table=src.parent/'revised' if src.name=='blind' else src
cache=tmp/'saved'
cache.mkdir()
n=0
entries=json.loads((src/'draw.json').read_bytes())['seeds']
all_rows=list(csv.DictReader((table/'scores.csv').open()))
for row,entry in zip(all_rows,gzip.decompress((table/'prefixes.gz').read_bytes()).splitlines(),strict=True):
    raw=json.loads(entry)
    p=int(raw['p'])
    h=int(raw['h'])
    arm=raw['arm']
    assert p//2==h//2==raw['block'] and (p==h)==(arm=='same')
    assert all(str(raw[k])==row[k] for k in ('block','arm','p','h'))
    path=src/arm/f'{p:02}.jsonl.gz'
    holes,pieces,t=read(path)
    *game,end=[json.loads(x)for x in gzip.open(path)]
    assert end['seed']==entries[p]
    assert t==raw['actual']
    s,e=starters(holes,pieces)
    assert raw['supply']==s and raw['edge']==e
    a,b=raw['area'],raw['both']
    for v in [s,e,a,b,t]:
        assert len(v)==100 and all(x<y for x,y in zip(v,v[1:]))
    assert all(i<=j<=k<=m<=r for i,j,k,m,r in zip(s,e,a,b,t))
    n+=len(t)
    obj=dict(supply=s,edge=e,area=a,both=b,actual=t,pieces=pieces,holes=holes,
             decision_wall_us=sum(r['wall_us'] for r in game),
             area_cpu_s=float(row['area_cpu_s']),both_cpu_s=float(row['both_cpu_s']))
    name=f'{arm}{p:02}.json'
    (cache/name).write_text(json.dumps(obj))
    if len(sys.argv)>3:
        fresh=json.loads((Path(sys.argv[3])/name).read_bytes())
        assert all(fresh[k]==v for k,v in obj.items() if not k.endswith('cpu_s'))
assert n==12800 and len(list(cache.glob('*.json')))==128
run(src,cache,tmp)
for f in ['scores.csv','report.json','prefixes.gz']:
    def contents(d):
        z=(d/f).read_bytes()
        return gzip.decompress(z) if f.endswith('.gz') else z
    assert contents(tmp)==contents(table)
print('checked',n,'prefixes and summary')
