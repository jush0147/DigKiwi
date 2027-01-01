"""Cross-check all example values, including constructed boards, by lock."""
from pathlib import Path
from recover import backup
import json,sys,subprocess,gzip
folder=Path(sys.argv[1])
cases=[(i,json.load(open(folder/f'ex{i}.json')))for i in [2,13,37,73,83,94,107,110,115]]
obs=[v['o']for i,v in cases]
rows=json.loads(subprocess.check_output(['node','evaluate.mjs'],input=json.dumps(obs).encode()))
out=[]
for (i,v),r in zip(cases,rows,strict=True):
    assert v['items']==r['items']and v['head']==r['head']
    assert v['values']=={k:r[k]for k in v['values']}
    assert r['unit']==v['unit']and r['edges']==v['edges']
    alt=backup(r)
    with gzip.open(folder/f'ex{i}.json.gz')as f:stats=json.load(f)['stats']
    assert len(v['items'])==stats['entries']
    if i==2:
        masks={a['mask']for a in v['items']if a['w']=='TI' and a['R']==8
               and a['stem'][:4]==[25664,25824,17056,21536] and a['jS']==4}
        group=sum(1<<s for s in [0,2,3,5,7])
        assert not any(m&group==group for m in masks)
        for s in [0,2,3,5,7]:
            need=group^(1<<s)
            assert any(m&need==need for m in masks)
    if i==83:
        masks={a['mask']for a in v['items']if a['R']==0 and a['stem'][:2]==[17152,25760]}
        assert {x for x in masks if not any(x!=y and x&y==x for y in masks)}=={24,102,228,612}
    if i==115:
        masks={a['mask']for a in v['items']if a['R']==9 and a['w']=='O' and a['stem'][0]==9889}
        assert masks=={1,2,4,8,16,144,272}
    if i==107:
        assert [k for k,a in v['head']if a['full']==r['full']]==[25696]
        assert [k for k,a in v['head']if a['k2']==r['k2']]==[26338]
    if i==110:
        selected=[a for a in v['items']if a['w']=='L' and a['R']==8]
        hits={s:[a for a in selected if a['mask']>>s&1]for s in range(10)}
        assert [s for s,lst in hits.items()if lst]==[4,5,6]
        start=[13024,9344,21056]
        assert all(a['jS']==3 for a in selected)
        assert all(a['stem'][:3]==start for a in hits[4])
        sets=[{a['stem'][3]for a in hits[s]if a['stem'][:3]==start}for s in (4,5,6)]
        assert all(sets)and len(set.union(*sets))==sum(map(len,sets))
    out.append(dict(i=i,source=v['name'],t=v['o']['locked'],unit=v['unit'],values=v['values'],
        repeated=alt,proof=stats))
print(json.dumps(out,indent=2))
