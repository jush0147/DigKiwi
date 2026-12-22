import csv,sys
from collections import Counter,defaultdict
from statistics import mean
from pathlib import Path

def load(file):
    return list(csv.DictReader(open(file)))
a=load(sys.argv[1])
old={(int(r['target']),r['seed']):r for r in load('../inc_fast_srs/blind_128.csv')}
src=Path('../inc_fast_srs/blind_seeds_128.txt').read_text().splitlines()[1:]
keys=list(a[0])[9:-1]
for t in (159,161,0):
    print('target',t)
    all_stops={}
    for mode in (['Physics','Stock','Aligned','Joint'] if t else ['Stock','Aligned']):
        selected=[r for r in a if r['mode']==mode and int(r['target'])==t]
        totals={k:sum(int(x[k]) for x in selected) for k in keys}
        print(mode,len(selected),totals)
        assert totals['checked']==totals['cross']+totals['other'] and not totals['interrupted']
        if t==0:assert len(selected)==1018 and all(x['result']!='ProvedFalse' for x in selected)
        by=defaultdict(list)
        for r in selected:by[r['seed']].append(r)
        print('unique seeds',len(by),'results',dict(Counter(r['result'] for r in selected)),
              'zero node hits',sum(int(r['nodes'])==0 and int(r['checked'])>0 for r in selected),
              'peak failed table',max(int(r['size']) for r in selected))
        if not t: continue
        ends=[]
        for seed in src:
            match=old[t,seed]
            ls=by[seed]
            assert all(r['finish']==match['pieces'] for r in ls)
            lock=int(ls[-1]['lock']) if ls and ls[-1]['result']=='ProvedFalse' else int(match['pieces'])
            if mode=='Stock':assert lock==int(match['inc8k_lock']),(seed,lock,match)
            if mode=='Physics':assert lock==int(match['st8k_lock']),(seed,lock,match)
            ends.append(lock)
        all_stops[mode]=ends
        print('mean stop',mean(ends),'before prod',sum(x<int(old[t,s]['prod_lock']) for s,x in zip(src,ends)))
    for x,y in [('Aligned','Stock'),('Stock','Physics'),('Joint','Aligned')] if t else []:
        diffs=[l-r for l,r in zip(all_stops[x],all_stops[y])]
        print(x,y,'earlier/tie/later',sum(x<0 for x in diffs),diffs.count(0),sum(x>0 for x in diffs),'delta',mean(diffs))
        print('changes',[(s,d) for s,d in zip(src,diffs) if d])
