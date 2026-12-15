"""Post hoc PIMC stability, no game outcomes inferred."""
from check import *
from collections import Counter
from statistics import mean,median

def analyze(path,ref):
    batches=list(map(json.loads,gzip.open(path)))
    assert [t['batch'] for t in batches]==list(range(33))
    assert len({t['worlds']['seed'] for t in batches})==33
    assert batches[0]['panel']==ref['panel']
    def signature(rows):
        return [(r['root'],r['action'],r['stage1']) for r in rows]
    data={r['root']:[] for r in ref['panel'][0]}
    agg={k:[] for k in data}
    choices=[Counter() for _ in range(3)]
    for t in batches[1:]:
        rows,chosen=t['panel']
        assert signature(rows)==signature(ref['panel'][0])
        assert rerun(rows,False)==rows and chosen==best(rows)['root']
        assert t['worlds']['scores']==[[r['root'],r['scores']] for r in rows]
        for r in rows:
            agg[r['root']].append(r['ranking'])
            data[r['root']]+=r['scores']
        for counts,arm in zip(choices,[rows,rerun(rows,True),pair_rows(rows)]):
            counts[best(arm)['root']]+=1
    gaps=[x-y for x,y in zip(agg[17],agg[21])]
    print('U/M/P',choices)
    print('17 minus 21',gaps,'mean',mean(gaps),'median',median(gaps))
    for k,x in data.items():
        assert len(x)==512 and min(x)>0
        print(k,'pooled',(3*(sum(x)//512)+sum(sorted(x)[-128:])//128)//4,'mean batch aggregate',mean(agg[k]))

if __name__=='__main__':
    analyze(Path(sys.argv[1]),load(Path(sys.argv[2]),'u')[1][71])
