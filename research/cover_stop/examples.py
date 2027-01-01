"""Check the chosen deadline examples and expose their certificate tables."""
from pathlib import Path
from collections import defaultdict
import json,gzip,sys
root=Path(sys.argv[1])
result=[]
for i in [5,9,49]:
    example=json.load(open(root/f'ex{i}.json'))
    with gzip.open(root/f'ex{i}.json.gz')as f:
        check=json.load(f)
    t=example['o']['locked']
    trial=next(a for a in json.load(gzip.open(f'blind/{i:02}.json.gz')) if a['joint']['t']==t)
    a,b=trial['joint'],trial['choice']
    out=dict(i=i,t=t,proof=check['stats'],unit=a['unit'],scores=a['head'],
             bounds=dict(b['head']+b['refined']),move=b['move'])
    if i==5:
        # First move reveals only R. At R=3 the second move reveals S.
        second=defaultdict(lambda:[set(),set()])
        for v in example['items']:
            assert v['stem'][0]==576 and v['jR']==1
            if v['R']!=3:continue
            assert v['jS']==2
            for j,k in enumerate(['early','mask']):
                second[v['stem'][1]][j].update(h for h in range(10)if v[k]>>h&1)
        out['R3']={m:[sorted(x),sorted(y)]for m,(x,y)in sorted(second.items())}
        assert out['R3'][12800]==[[1,5,7,8,9]]*2
        assert out['R3'][4164]==[[],[0,1,5,6,7,8,9]]
        assert a['head']==[[576,[306,1708,1708,1708,2014,1912,1912]]]
    if i==9:
        assert {k:(x[0],x[2])for k,x in a['head']}=={12960:(792,1606),704:(0,2342)}
    if i==49:
        assert b['refined']==[] and b['move']==25696
        assert {k:x[2:]for k,x in b['head']}=={25696:[2578,2628],25217:[304,304]}
    result.append(out)
print(json.dumps(result,indent=2))
