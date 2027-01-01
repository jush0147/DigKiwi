"""Offline scoring of paired normalized landing keys. See METHOD.md."""
from fractions import Fraction
import json,sys
from pathlib import Path
from statistics import mean

def score(data,submissions):
    ids=[s['id']for s in submissions]
    if any(type(i)!=int for i in ids)or sorted(ids)!=list(range(len(data))):
        raise ValueError('expected one pair per question')
    rows=[]
    for row in submissions:
        i=row['id']
        ref=data[i]
        h={int(k):v for k,v in ref['head'].items()}
        keys=row['early'],row['late']
        if any(type(k)!=int or k not in ref['legal']for k in keys):
            raise ValueError(f'question {i} requires two legal landing keys')
        opt=[max(v[j]for v in h.values())for j in [0,1]]
        achieved=[h.get(keys[j],[0,0])[j]for j in [0,1]]
        scale=2*ref['unit']
        rows.append(dict(id=i,switch=keys[0]!=keys[1],both=achieved==opt,
            loss=float(Fraction(sum(opt)-sum(achieved),scale)),
            bestFixedLoss=float(Fraction(sum(opt)-max(map(sum,h.values())),scale))))
    rows.sort(key=lambda v:v['id'])
    return dict(n=len(rows),changed=sum(x['switch']for x in rows),both=sum(x['both']for x in rows),
        meanLoss=mean(x['loss']for x in rows),bestFixedMeanLoss=mean(x['bestFixedLoss']for x in rows),
        items=rows)

def test(data):
    def testrow(i,r):
        return dict(id=i,**{k:int(max(r['head'],key=lambda m:r['head'][m][j]))
             for j,k in enumerate(['early','late'])})
    rows=[testrow(i,r)for i,r in enumerate(data)]
    s=score(data,rows)
    assert s['both']==s['changed']==18 and s['meanLoss']==0
    for row in rows:row['late']=row['early']
    f=score(data,rows)
    assert f['both']==f['changed']==0 and f['meanLoss']>=s['bestFixedMeanLoss']>0
    for bad in (rows[1:],rows+rows[:1],[dict(rows[0],early=-1)]+rows[1:]):
        try:score(data,bad)
        except ValueError:continue
        raise AssertionError('invalid test input was accepted')
    print('18 disjoint optima. Best single-action mean regret',s['bestFixedMeanLoss'])
if __name__=='__main__':
    data=json.load(open(Path(__file__).parent/'results'/'direct.json'))
    if sys.argv[1]=='--test':test(data)
    else:print(json.dumps(score(data,json.load(open(sys.argv[1]))),indent=2))
