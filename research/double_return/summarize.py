"""All percentages below are equal weighted over positions, not games."""
from score import *
def read(name):
    return [{k:v if k in ['source','id','act'] else int(v) for k,v in r.items()}
            for r in csv.DictReader(open(name))]
def report(rows):
    def pct(p):
        return float(100*sum(F(r[p],r['den']) for r in rows)/len(rows))
    for p in policies+extra:
        games={(r['source'],r['id'].split('.')[1]) for r in rows if r[p]!=r['all']}
        print(f'{p:11} {pct(p):8.4f}',sum(bool(r[p]) for r in rows),sum(r[p]!=r['all'] for r in rows),
              sum((not r[p]) and bool(r['all']) for r in rows),len(games))
    print('oracle above both',sum(r['oracle']>r['both'] for r in rows),
          'both-alpha-beta+legal',dict(sorted(Counter(r['both']-r['early_r']-r['early_s']+r['all'] for r in rows).items())))
    print('two-step only',[(i,r['id']) for i,r in enumerate(rows)
                           if r['both']==r['all']<r['oracle']])
    print('split & paired both lose',sum(r['all']>max(r['split'],r['paired']) for r in rows))
    for name in ['dev','trial',3,4,5]:
        block=[r for r in rows if name in [r['source'],r['g']]]
        print(name,len(block),sum(r['all']>0 for r in block),
              *(sum(r['all']!=r[p] for r in block) for p in ['one','split','paired','no_block','no_cover','no_double','no_mid','oracle']))
def analyze(rows,bounds):
    for p in ['all','no_double','no_cover','split','paired','no_block','no_mid']:
        print(p,'lo=exact, hi=exact, lo=hi, hi_restricted<exact, hi_restricted<lo',
                *(sum(v) for v in zip(*[(r[p]==b['lo_'+p], r[p]==b['hi_'+p],
                     b['lo_'+p]==b['hi_'+p], b['hi_'+p]<r['all'], b['hi_'+p]<b['lo_all'])
                     for r,b in zip(rows,bounds,strict=True)])))
    for p in ['lo_all','hi_all']:
        print(p,float(100*sum(F(b[p],r['den']) for r,b in zip(rows,bounds))/len(rows)))
    for i in [76,82,236,418,688,1312,1574,1734,1838]:
        print(i,rows[i]['id'],*[rows[i][k] for k in ['den']+policies+extra])
if __name__=='__main__':
    data=read('points.csv')
    report(data)
    analyze(data,read('bounds.csv'))
